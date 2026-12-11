'use strict';
const $ = id => document.getElementById(id);
const state = {symbol:'XAUUSD',frame:'M15',tab:'signals',zone:'UTC',data:null,busy:false,hover:-1};
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const number = (value, digits=2) => value === null || value === undefined || !Number.isFinite(Number(value)) ? '—' : new Intl.NumberFormat('en-US',{minimumFractionDigits:digits,maximumFractionDigits:digits}).format(value);
const money = (value, currency=state.data?.observation?.currency) => {
  if (value === null || value === undefined) return '—';
  return currency ? `${number(value)} ${currency}` : number(value);
};
const switchState = value => value === true ? 'Bật' : value === false ? 'Tắt' : 'Chờ snapshot';
const date = (value, compact=false) => !value ? 'Chưa ghi nhận' : new Intl.DateTimeFormat('vi-VN',{timeZone:state.zone,day:'2-digit',month:'2-digit',...(compact?{}:{hour:'2-digit',minute:'2-digit',second:'2-digit'}),hour12:false}).format(new Date(value));
const badge = (text, tone='') => `<span class="badge ${esc(tone)}">${esc(text)}</span>`;
const empty = (title, text='') => `<div class="empty"><strong>${esc(title)}</strong>${esc(text)}</div>`;
const row = (name,value) => `<div class="detail-row"><span>${esc(name)}</span><strong>${esc(value)}</strong></div>`;
const labels = {
  EXCLUSIVE_EA_REQUEST_BUDGET_SCOPE:'EA này giới hạn 100 yêu cầu/24 giờ trượt, dành 20 cho đóng lệnh; không tính được request từ terminal/EA khác. Không chạy song song bot khác hoặc trade tay.',
  MANUAL_MAINTENANCE_REVIEW_REQUIRED:'Lịch tuần lấy từ MT5; ngoại lệ bảo trì/ngày lễ và tin crypto bất ngờ cần người vận hành kiểm tra, nhập bộ chặn và xác nhận lại mỗi 24 giờ.',
  BROKER_ORDER_REQUEST_BUDGET_NOT_IMPLEMENTED:'Chưa có giới hạn cứng số yêu cầu đặt/sửa/đóng lệnh theo ngày; cơ chế thử đóng lại cần được giới hạn.',
  HOLIDAY_SESSION_GAP_GUARD_NOT_IMPLEMENTED:'Chưa đối chiếu lịch đóng cửa sớm/ngày nghỉ riêng của từng sản phẩm.',
  CASH_ADJUSTMENTS_REQUIRE_RECONCILIATION:'Điều chỉnh tiền và các phí không nằm trong deal BUY/SELL cần đối chiếu Account MetriX.',
  DEMO_EXECUTION_NOT_VALIDATED:'Chưa thử khớp lệnh, mất kết nối và phục hồi end-to-end trên demo.',
  NO_PROFITABILITY_EVIDENCE:'Model hiện chưa chứng minh lợi thế sau chi phí; còn thiếu walk-forward, portfolio replay và forward test.',
  NO_TICK_BY_TICK_ONLINE_LEARNING:'Có thu dữ liệu và train lại định kỳ; không tự học từng tick hoặc tự nâng cấp champion.',
  RULE_TRIAL_SYMBOL_NOT_ENABLED:'Mã này chưa được thêm vào danh sách thử nghiệm demo có giới hạn.',
  FX_TRIAL_COST_RESERVE_UNCONFIRMED:'EURUSD/USDJPY cần reserve chi phí bảo thủ trước khi được gửi lệnh.',
  FX_RULE_TRIAL_NO_ML_PROBABILITY:'Thử nghiệm rule-only: không diễn giải như xác suất thắng của ML.',
  REGIME_HIGH_VOLATILITY:'Biến động M15 cao hơn ngưỡng an toàn của chiến lược; không đuổi theo giá.',
  REGIME_LOW_LIQUIDITY:'Thanh khoản/biến động M15 quá thấp cho chiến lược này.',
  H1_SETUP_NOT_ALIGNED:'Xu hướng H4 chưa có xác nhận setup H1 cùng chiều.',
  M15_ENTRY_NOT_ALIGNED:'H4/H1 đã có hướng nhưng nến M15 chưa xác nhận điểm vào; bot chờ thay vì vào muộn.'
};

async function api(path, options={}) {
  const response = await fetch(path,{credentials:'same-origin',cache:'no-store',...options});
  if (!response.ok) { const error = new Error(`HTTP ${response.status}`); error.status=response.status; throw error; }
  return response.json();
}
function showLogin(message='') {
  $('loading').hidden=true; $('app').hidden=true; $('login').hidden=false; $('loginError').textContent=message;
}
async function refresh() {
  if (state.busy || document.hidden) return;
  state.busy=true; $('refresh').disabled=true;
  try {
    const data=await api(`/ui/data?symbol=${encodeURIComponent(state.symbol)}&timeframe=${state.frame}`);
    state.data=data; $('loading').hidden=true; $('login').hidden=true; $('app').hidden=false; $('networkError').hidden=true;
    render();
  } catch(error) {
    $('loading').hidden=true;
    if(error.status===401) showLogin();
    else if (state.data) {
      $('networkError').hidden=false;
      $('networkError').textContent='Không cập nhật được server. Các số đang hiển thị là dữ liệu cũ; không xem là trạng thái hiện tại.';
      $('connection').textContent='Mất kết nối'; $('connection').className='badge red';
    } else showLogin('Chưa kết nối được backend. Kiểm tra SSH tunnel và thử lại.');
  } finally { state.busy=false; $('refresh').disabled=false; }
}
function metric(label,value,note) {
  return `<div class="metric"><span class="metric-label">${esc(label)}</span><strong class="metric-value">${esc(value)}</strong><span class="metric-note">${esc(note)}</span></div>`;
}
function render() {
  const d=state.data,a=d.observation,r=d.risk,p=r.policy,ready=d.readiness;
  const fresh=d.observation_age_seconds!==null && d.observation_age_seconds<=120;
  const connected=d.execution.mt5_terminal_connected;
  $('connection').textContent=connected?'MT5 đã kết nối':'Chờ xác định tài khoản MT5';
  $('connection').className=`badge ${connected?'green':'amber'}`;
  const account=d.observed_account ? `Tài khoản ${d.observed_account}` : 'Chờ tài khoản MT5';
  $('subtitle').textContent=[account,a.server,Object.keys(ready.symbols).join(' / ')].filter(Boolean).join(' · ');
  $('safety').innerHTML=`${badge(ready.execution_mode,'amber')}<p>${ready.auto_entry_ready?'Backend báo sẵn sàng; vẫn cần kiểm tra quyền và trạng thái EA.':'Bot chưa được phép tự đặt lệnh. Thu thập dữ liệu và nghiên cứu vẫn hoạt động.'}</p><a href="#risk">Xem điều kiện →</a>`;
  const trials=(d.rule_trials||[]).filter(t=>t.enabled);
  const exemptions=trials.filter(t=>t.daily_weekly_trade_caps_waived).map(t=>t.symbol);
  const countsWaived=p.demo_pullback_waive_counts && a.trade_counts_waived;
  const countText=(amount,limit)=>amount==null?'—':countsWaived?`${amount} · không giới hạn số lệnh`:`${amount} / ${limit}${tradeCapNote}`;
  const tradeCapNote=exemptions.length ? ` (trừ ${exemptions.join(', ')})` : '';
  if(trials.length){const names=trials.map(t=>`${t.symbol} ≤ ${money(t.cash_cap,'USD')}/lệnh`).join(' · ');const costs=trials.every(t=>t.cost_model_confirmed ?? t.cost_reserve_confirmed);$('safety').innerHTML=`${badge('RULE-ONLY DEMO TRIAL','amber')}<p>${esc(names)} · không bịa xác suất ML. Chi phí/reserve ${costs?'đã xác nhận':'chưa xác nhận — không thể vào lệnh'} · Backend ${esc(ready.execution_mode)} · Algo/EA ${switchState(a.algo_enabled)} / ${switchState(a.ea_execution_enabled)} · ${ready.auto_entry_ready?'qua kiểm tra vận hành; còn cổng tín hiệu':'đang có điều kiện chặn'}.</p><a href="#operations">Phiên & cảnh báo →</a>`;}
  $('metrics').innerHTML=metric('Balance',money(a.balance),'Số dư MT5 quan sát')+
    metric('Equity',money(a.equity),`P/L thả nổi: ${a.equity!=null && a.balance!=null?money(a.equity-a.balance):'—'}`)+
    metric('P/L ngày · Prague',money(r.day_net),'Gồm floating, commission và swap')+
    metric('Dư địa lỗ ngày FTMO',money(r.ftmo_daily_room_estimate),'Đối chiếu trong FTMO Account MetriX');
  $('accountFreshness').textContent=fresh?'Snapshot mới':'Snapshot thiếu / cũ';
  $('accountFreshness').className=`badge ${fresh?'green':'amber'}`;
  $('accountDetails').innerHTML=row('Loại tài khoản FTMO',r.profile || 'Chưa xác minh')+row('Vị thế / lệnh chờ',a.positions_count===undefined?'—':`${a.positions_count} / ${a.pending_orders_count}`)+
    row('Lệnh mở hôm nay',countText(a.trades_today,p.max_trades_per_day))+row('Lệnh mở tuần này',countText(a.trades_week,p.max_trades_per_week))+
    row('Quyền Algo / EA',a.algo_enabled===undefined?'Chưa quan sát':`${a.algo_enabled?'Bật':'Tắt'} / ${a.ea_execution_enabled?'Bật':'Tắt'}`)+row('Snapshot lúc',date(d.observation_at));
  $('equityRange').textContent=`${d.equity_history.length} snapshot`;
  renderExecution();renderPullback();
  renderMarket();renderModels();renderRisk();renderNews();renderJournal();
  renderOperations();
  $('updated').textContent=`BACKEND ${date(d.server_time)} · ${state.zone==='UTC'?'UTC':'VIỆT NAM'} · UI 15s / MT5 ~60s`;
  drawCandles();drawEquity();
}
function renderExecution() {
  const x=state.data.execution, latest=x.last_authorized_signal, lease=x.lease||{available:false,accounts:[]};
  const activeLease=lease.accounts[0];
  const autoOn=x.backend_auto_armed&&x.mt5_terminal_connected&&x.mt5_algo_enabled&&x.ea_execution_enabled;
  const problem=latest?.state==='EXPIRED_WITHOUT_EA_REPORT'||!lease.available;
  $('executionBadge').textContent=problem?'CẦN ĐỐI CHIẾU':autoOn?'ĐÃ BẬT GIAO DỊCH DEMO':'CHƯA BẬT GIAO DỊCH';
  $('executionBadge').className=`badge ${problem?'red':autoOn?'green':'amber'}`;
  const latestText=!latest?'Chua co tin hieu duoc cap quyen':`${latest.side} ${latest.symbol} | ${date(latest.time)} | ${latest.state}`;
  const leaseText=!lease.available?'Khong doc duoc Redis lease':!activeLease?'Khong co lease giu cho':`Dang giu boi ${activeLease.owner_signal_id.slice(0,8)}... | con ${activeLease.ttl_seconds<0?'khong xac dinh':Math.ceil(activeLease.ttl_seconds/60)+' phut'}`;
  const funnel=(x.decision_funnel_24h||[]).map(item=>{
    const blocker=item.top_blockers?.[0];
    return `${item.symbol}: ${item.candidates} ung vien / ${item.authorized} duoc cap quyen / ${item.final_entries} gui EA${blocker?` · chan: ${blocker.reason} (${blocker.count})`:''}`;
  }).join(' | ') || 'Chua co du lieu 24h';
  $('executionDetails').innerHTML=row('Backend / demo-only',`${x.backend_mode} / ${x.backend_auto_armed?'Bat':'Tat'}`)+
    row('MT5 kết nối / Algo / EA',`${x.mt5_terminal_connected?'Đã kết nối':'Chờ heartbeat'} / ${switchState(x.mt5_algo_enabled)} / ${switchState(x.ea_execution_enabled)}`)+
    row('Lease tai khoan',leaseText)+row('Tin hieu duoc cap quyen gan nhat',latestText)+row('Phieu chan doan 24h',funnel);
  $('executionNote').textContent=x.note;
}
function renderPullback() {
  const panel=state.data.pullback;
  $('pullbackPanel').hidden=!panel || (!panel.enabled && !panel.demo_auto && !panel.history);
  if($('pullbackPanel').hidden) return;
  $('pullbackMode').textContent=panel.demo_auto?'Giao dịch FTMO-Demo':panel.enabled?'Đang mô phỏng':'Tạm dừng mô phỏng';
  const history=panel.history;
  const pct=value=>value==null?'—':number(value*100,1)+'%';
  if(history){
    $('pullbackHistory').innerHTML=table(
      ['Chiến thuật','Số lệnh','Lệnh/tuần','Tỷ lệ lãi','R/lệnh sau phí','R/lệnh khi phí ×2'],
      [['Hồi giá M15',history],['Theo xu hướng',history.comparison?.baseline]].filter(([,v])=>v)
        .map(([name,v])=>[name,number(v.selected_trades,0),number(v.trades_per_week,2),pct(v.net_win_rate),number(v.mean_net_r,3),number(v.stress_2_mean_net_r,3)])
    );
    const range=[history.start_utc,history.end_utc].map(ts=>new Date(ts).toLocaleDateString('vi-VN',{timeZone:'UTC'})).join(' – ');
    $('pullbackPeriod').textContent=`Kiểm định ngoài mẫu ${range}. Có ${number(history.zero_weeks,0)}/${number(history.full_weeks,0)} tuần trọn vẹn không có lệnh; khoảng trống dài nhất ${number(history.longest_gap_days,1)} ngày. R là mức lỗ dự kiến tại điểm dừng ban đầu.`;
    if(history.tp_within_15m_count!=null){
      $('pullbackPeriod').textContent+=` Trong ${number(history.selected_trades,0)} lệnh, ${number(history.tp_within_15m_count,0)} lệnh chạm mục tiêu có lãi trong nến M15 đầu, ${number(history.tp_within_30m_count,0)} lệnh trong hai nến đầu (tính cả nến đầu).`;
    }
    const coverage=Object.entries(history.spread_coverage || {}).map(([s,v])=>s+' '+pct(v));
    if(coverage.length) $('pullbackPeriod').textContent+=' Tỷ lệ nến M15 có spread dương trong giới hạn: '+coverage.join(' · ')+'.';
  } else {
    $('pullbackHistory').innerHTML='';
    $('pullbackPeriod').textContent='Chưa có báo cáo kiểm định trên khoảng lịch sử chung của bốn mã.';
  }
  const forward=panel.forward;
  const counts=forward?.counts;
  $('pullbackCounts').textContent=panel.demo_auto?'Lệnh demo được gửi khi đủ tín hiệu. Xem kết quả MT5 trong Nhật ký.':counts?`24 giờ qua · ${counts.setups} tín hiệu · ${counts.pending} đang theo dõi · ${counts.target} chạm mục tiêu · ${counts.stop} chạm dừng lỗ · ${counts.timeout} hết hạn · ${counts.incomplete} thiếu báo giá`:'Đang chờ dữ liệu của tài khoản MT5.';
  const reasonNames={PULLBACK_NOT_CONFIRMED:'Chưa có nến hồi giá xác nhận',PULLBACK_TARGET_WITHIN_COST:'Mục tiêu quá gần so với chi phí',PULLBACK_STOP_WITHIN_SPREAD:'Điểm dừng nằm trong spread',PULLBACK_ENTRY_WINDOW_CLOSED:'Báo giá đến trễ sau khi nến đóng',SPREAD_ATR_TOO_HIGH:'Spread cao so với biên độ nến',SHADOW_PULLBACK_OBSERVED:'Đã ghi điểm vào mô phỏng',H4_TREND_NOT_ALIGNED:'H4 chưa rõ xu hướng',H1_SETUP_NOT_ALIGNED:'H1 chưa xác nhận',M15_ENTRY_NOT_ALIGNED:'M15 chưa xác nhận',REGIME_HIGH_VOLATILITY:'Biến động cao',REGIME_LOW_LIQUIDITY:'Thanh khoản thấp'};
  const scans=Object.entries(panel.latest_scans || {}).sort(([a],[b])=>a.localeCompare(b));
  $('pullbackScans').textContent=scans.map(([s,v])=>`${s} · ${reasonNames[v.reason] || v.reason} (${date(v.at)})`).join('  |  ');
  const names={PENDING:'Theo dõi',TARGET:'Chạm mục tiêu',STOP:'Chạm dừng lỗ',TIMEOUT:'Hết hạn',INCOMPLETE:'Thiếu báo giá'};
  const recent=forward?.recent || [];
  $('pullbackSetups').innerHTML=recent.length?table(['Giờ','Mã','Hướng','Giá vào','Dừng lỗ','Mục tiêu','Quan sát','R sau phí ước tính'],recent.slice(0,12).map(s=>{
    const digits=s.symbol==='EURUSD'?5:s.symbol==='USDJPY'?3:2;
    return [date(s.signal_at),s.symbol,s.side,number(s.entry,digits),number(s.stop,digits),number(s.target,digits),names[s.status]||s.status,number(s.estimated_net_r,3)];
  })):'';
}

function renderMarket() {
  const m=state.data.market,q=m.quote,pip=state.data.readiness.symbols[m.symbol].pip_size;
  const digits=m.symbol==='EURUSD'?5:m.symbol==='USDJPY'?3:2;
  const quoteAge=q?(new Date(state.data.server_time)-new Date(q.timestamp_utc))/1000:null;
  $('marketFreshness').textContent=q?(quoteAge>120?'Báo giá cũ':'Báo giá mới'):'Chờ báo giá';
  $('marketFreshness').className=`badge ${q&&quoteAge<=120?'green':'amber'}`;
  $('quote').innerHTML=q?`<strong>${number(q.bid,digits)}</strong><span>BID</span><span>ASK ${number(q.ask,digits)}</span><span>Spread ${number((q.ask-q.bid)/pip,2)} pip</span>`:'<span>Chờ báo giá quan sát từ MT5. Nến bên dưới là lịch sử, không phải giá live.</span>';
  $('barAsOf').textContent=q?`Quote ${date(q.timestamp_utc)}`:'Không có snapshot quote';
  $('chartEmpty').hidden=m.candles.length>0;
  const last=m.candles.at(-1);$('candleReadout').textContent=last?ohlc(last):'Chờ nến đã đóng từ MT5.';
  $('barTable').innerHTML=table(['Thời gian','Open','High','Low','Close'],m.candles.slice(-10).reverse().map(c=>[date(c.time),number(c.open,digits),number(c.high,digits),number(c.low,digits),number(c.close,digits)]));
  $('analysisTime').textContent=m.analysis_as_of?`Chỉ báo tại ${date(m.analysis_as_of)}`:'Chưa đủ dữ liệu để tính chỉ báo';
  $('regime').innerHTML=m.analysis_error?badge(m.analysis_error,'amber'):
    `${badge(`H4 · ${m.regime}`)}${badge(`H1 · ${m.setup}`)}${badge(m.entry_aligned?'M15 đồng thuận':'M15 chưa đồng thuận','amber')}<span>Chỉ là trạng thái kỹ thuật, chưa qua toàn bộ cổng đặt lệnh.</span>`;
  const specs=[['RSI · M15','m15_rsi14',1],['ATR · M15','m15_atr14',digits],['ATR percentile','m15_atr_percentile',1],['ADX · H4','h4_adx14',1],['RSI · H1','h1_rsi14',1],['Spread / ATR','spread_atr_ratio',3],['EMA 20–50 · H4','h4_ema20_50_atr',3],['EMA 50–200 · H4','h4_ema50_200_atr',3],['EMA 20–50 · H1','h1_ema20_50_atr',3],['EMA 9–20 · M15','m15_ema9_20_atr',3],['Volume z-score','tick_volume_zscore',2],['Range / ATR','m15_range_atr',2]];
  $('features').innerHTML=specs.map(([title,key,n])=>`<div class="feature"><span>${esc(title)}</span><strong>${number(m.features[key],n)}</strong><small>${key.includes('ema')?'Chuẩn hóa theo ATR':key==='spread_atr_ratio'?'Spread quan sát gần nhất':'Nến đã đóng'}</small></div>`).join('');
}
function renderModels() {
  $('modelCards').innerHTML=Object.keys(state.data.readiness.symbols).map(symbol=>{
    const m=state.data.training.symbols[symbol] || {},metrics=m.metrics || {},select=metrics.selected_strategy || {};
    const auc=metrics.primary?.roc_auc,champion=state.data.readiness.symbols[symbol].champion_id;
    const stateText={UNCHANGED_REAL_HISTORY:'Dữ liệu chưa đổi · bỏ qua train trùng',CANDIDATE_TRAINED_NOT_PROMOTED:'Đã train · chưa duyệt',BUILDING_DATASET:'Đang dựng tập dữ liệu',TRAINING_CANDIDATE:'Đang train',BLOCKED:'Đang bị chặn'}[m.state] || 'Chờ báo cáo train';
    const ref=metrics.rule_only_ohlc_reference;
    const reference=ref?`<details><summary>Tham chiếu rule-only · OHLC</summary>${row('Lệnh không chồng lấn',number(ref.selected_trades,0))}${row('Tỷ lệ net dương',ref.net_win_rate===null?'—':number(ref.net_win_rate*100,1)+'%')}${row('Kỳ vọng net R',number(ref.mean_net_r,3))}<small>Holdout lịch sử sau chi phí giả định; chưa replay đủ tin tức, maintenance, khóa rủi ro. Không phải xác suất lệnh tiếp theo.</small></details>`:'';
    return `<article class="model-card"><div class="model-top"><strong class="model-name">${esc(symbol)}</strong>${badge(champion?'Có champion':'Chưa có champion','amber')}</div><div class="model-stats"><div><span>AUC · holdout</span><strong>${number(auc,3)}</strong></div><div><span>Mẫu ứng viên</span><strong>${number(m.candidate_rows,0)}</strong></div><div><span>Lệnh ML chọn</span><strong>${number(select.selected_trades,0)}</strong></div><div><span>Kỳ vọng ML · net R</span><strong>${number(select.mean_net_r,3)}</strong></div></div><p class="model-status">${esc(stateText)}${m.reason?' · '+esc(m.reason):''}</p><small>LightGBM + XGBoost · ngưỡng 0.62</small><small>${esc(m.model_id || 'Chưa có model ID')}</small>${reference}<details><summary>Điều kiện model còn thiếu</summary><ul class="limitations">${(m.eligibility?.blockers || ['Chưa có báo cáo kiểm định']).map(code=>`<li>${esc(code)}</li>`).join('')}</ul></details></article>`;
  }).join('');
}
function renderRisk() {
  const trials=(state.data.rule_trials||[]).filter(t=>t.enabled);
  $('riskBadge').textContent=state.data.pullback?.demo_auto?(state.data.readiness.auto_entry_ready?'DEMO AUTO · SẴN SÀNG':'DEMO AUTO · CHỜ ĐIỀU KIỆN'):trials.length?'THỬ NGHIỆM DEMO · CHƯA CHỨNG MINH LỢI THẾ':'CHƯA ĐỦ ĐIỀU KIỆN AUTO';
  const r=state.data.risk,p=r.policy;
  const rows=[
    ['FTMO · sàn equity tổng',money(r.ftmo_total_floor)],
    ['Bot · dừng mở lệnh ngày',`${number(p.internal_daily_stop_pct)}%`],
    ['Bot · dừng mở lệnh tuần',`${number(p.internal_weekly_stop_pct)}%`],
    ['Bot · drawdown tổng nội bộ',`${number(p.internal_total_drawdown_pct)}%`],
    trials.length ? ['Trial · rủi ro dự kiến/lệnh',trials.map(t=>`${t.symbol} ≤ ${money(t.cash_cap,'USD')} / ${number(t.risk_pct)}%`).join(' · ')]
      : ['Bot · rủi ro dự kiến tối đa/lệnh',`${number(p.risk_per_trade_pct)}%`],
    ['Vị thế đồng thời / khoảng cách','1 / '+number(p.min_seconds_between_trades/60,0)+' phút'],
    ['Khóa theo chuỗi thua',p.demo_pullback_waive_counts?'Đã tạm tắt':`${p.max_consecutive_losses_day} trong ngày / ${p.max_consecutive_losses_global} toàn cục`],
    ['TP / SL / giữ lệnh',`${p.label_tp_atr_mult} ATR / ${p.label_sl_atr_mult} ATR / ${p.max_hold_minutes} phút`],
  ];
  if(trials.some(t=>t.daily_weekly_trade_caps_waived)) rows.push(['Hạn mức số lệnh','BTC trial được miễn hạn mức số lệnh ngày và tuần']);
  $('riskLimits').innerHTML=rows.map(([title,value])=>`<div class="risk-row"><span>${esc(title)}</span><strong>${esc(value)}</strong></div>`).join('');
  $('blockers').innerHTML=state.data.readiness.blockers.map(code=>`<code>${esc(code)}</code>`).join('');
  $('limitations').innerHTML=state.data.limitations.map(code=>`<li>${esc(labels[code] || code)}</li>`).join('');
}
function renderNews() {
  const d=state.data;
  if(d.calendar_error){$('news').innerHTML=empty('Không xác minh được lịch tin','Không được coi là không có tin.');return;}
  $('news').innerHTML=d.news.length?d.news.slice(0,6).map(n=>`<div class="news-row"><div class="news-date">${esc(date(n.start,true))}</div><div>${badge(n.currency)} ${n.all_day?badge('CHẶN CẢ NGÀY','amber'):badge('HIGH IMPACT','red')}<strong>${esc(n.name || 'Sự kiện quan trọng')}</strong><small>${esc(n.all_day?`${date(n.start)} → ${date(n.end)}`:date(n.start))}</small></div></div>`).join(''):empty('Chưa có sự kiện để hiển thị','Kiểm tra trạng thái nguồn và độ mới của lịch tin.');
}
function renderOperations(){
  $('sessionContext').innerHTML=(state.data.sessions||[]).map(s=>`<div class="feature"><span>${esc(s.name)}</span>${badge(s.active?'Trong phiên':'Ngoài phiên',s.active?'green':'')}<small>${esc(s.local_time.slice(11,16))} · ${esc(s.timezone)}</small></div>`).join('');
  $('operatingNotices').innerHTML=(state.data.operating_notices||[]).map(n=>`<div class="news-row"><div>${badge(n.symbol)}</div><div>${badge(n.action,n.action==='BLOCK'?'red':'amber')}<strong>${esc(n.note)}</strong><small>${esc(date(n.starts_at))} → ${esc(date(n.ends_at))} · ${esc(n.source)}</small></div></div>`).join('')||empty('Chưa có thông tin vận hành còn hiệu lực','Trial BTC cần xác nhận đã kiểm tra tin và lịch bảo trì trước khi mở lệnh.');
}
$('noticeForm').addEventListener('submit',async event=>{
  event.preventDefault();const button=event.currentTarget.querySelector('button');button.disabled=true;
  const key=$('noticeAdmin').value;$('noticeAdmin').value='';
  try{await api('/v2/admin/notices',{method:'POST',headers:{'Content-Type':'application/json','X-Admin-Secret':key},body:JSON.stringify({symbol:$('noticeSymbol').value,action:$('noticeAction').value,starts_at:$('noticeStart').value+':00Z',ends_at:$('noticeEnd').value+':00Z',note:$('noticeText').value,source:$('noticeSource').value})});$('noticeResult').textContent='Đã lưu. Các chốt rủi ro vẫn giữ nguyên.';await refresh();}
  catch(error){$('noticeResult').textContent=`Chưa lưu (${error.message}). Kiểm tra khóa Admin, giờ UTC và thời hạn REVIEW tối đa 24 giờ.`;}
  finally{button.disabled=false;}
});
function table(headers,rows) {
  return `<table><thead><tr>${headers.map(h=>`<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(cells=>`<tr>${cells.map(cell=>`<td>${esc(cell)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}
function renderJournal() {
  const d=state.data;
  if(state.tab==='signals') $('journal').innerHTML=d.signals.length?table(['Thời gian','Mã','Ứng viên','Quyết định','Lý do'],d.signals.map(s=>[date(s.time),s.symbol,s.candidate,s.decision,s.reasons.join(' · ')])):empty('Chưa có quyết định được ghi nhận','Cuối tuần, giá cũ hoặc thiếu điều kiện đầu vào không tạo ra một tín hiệu giao dịch giả.');
  if(state.tab==='orders') {
    const reasons={MT5_REASON_4:'Chạm SL',MT5_REASON_5:'Chạm TP'};
    $('journal').innerHTML=d.orders.length?table(
      ['Mở lúc','Phiên','Mã','Phía','Lot','Kết quả','Giữ lệnh','Entry','SL','TP','Spread (pip)','P/L giá','Phí','P/L ròng'],
      d.orders.map(o=>{
        const held=o.closed_at?number((new Date(o.closed_at)-new Date(o.opened_at))/60000,1)+' phút':'—';
        const result=reasons[o.close_reason] || o.close_reason || o.status;
        return [date(o.opened_at),(o.sessions || []).join(' + ') || 'Ngoài các phiên chính',o.symbol,o.side,number(o.volume),
                result,held,number(o.entry,5),number(o.sl,5),number(o.tp,5),number(o.spread_pips),money(o.pnl),
                money(o.commission),money(o.net_pnl)];
      })
    ):empty('Chưa có lệnh trong nhật ký','Kết quả khớp lệnh sẽ xuất hiện sau khi bot nhận được báo cáo MT5.');
  }
  if(state.tab==='positions') {const positions=d.observation.positions || [];$('journal').innerHTML=positions.length?table(['Ticket','Mã','Phía','Lot','Entry','SL','TP','P/L','Swap'],positions.map(p=>[p.ticket,p.symbol,p.side,number(p.volume),number(p.entry,5),p.sl?number(p.sl,5):'KHÔNG CÓ SL',p.tp?number(p.tp,5):'KHÔNG CÓ TP',money(p.profit),money(p.swap)])):empty(d.observation_at?'Không có vị thế trong snapshot MT5':'Chưa nhận snapshot MT5',d.observation_at?`Quan sát lúc ${date(d.observation_at)}; không khẳng định trạng thái sau thời điểm này.`:'Không suy diễn số vị thế bằng 0 khi chưa có dữ liệu.');}
}
function canvasContext(id) {
  const canvas=$(id),box=canvas.getBoundingClientRect(),ratio=window.devicePixelRatio || 1;
  if(!box.width || !box.height)return null;
  canvas.width=box.width*ratio;canvas.height=box.height*ratio;
  const ctx=canvas.getContext('2d');ctx.scale(ratio,ratio);ctx.font='9px Consolas, monospace';
  return {ctx,width:box.width,height:box.height};
}
function ohlc(c) {return `${date(c.time)}  O ${number(c.open,5)}  H ${number(c.high,5)}  L ${number(c.low,5)}  C ${number(c.close,5)}`;}
function drawCandles() {
  const surface=canvasContext('candles');if(!surface || !state.data)return;
  const {ctx,width,height}=surface,candles=state.data.market.candles;if(!candles.length)return;
  const left=8,right=67,top=13,bottom=26,plotW=width-left-right,plotH=height-top-bottom;
  const lows=candles.map(c=>c.low),highs=candles.map(c=>c.high);let low=Math.min(...lows),high=Math.max(...highs);
  const padding=(high-low)*.09 || high*.0002;low-=padding;high+=padding;
  const y=value=>top+(high-value)/(high-low)*plotH,step=plotW/candles.length;
  ctx.strokeStyle='#eeefeb';ctx.fillStyle='#7b8178';ctx.lineWidth=1;
  for(let i=0;i<5;i++){const value=low+(high-low)*i/4,py=y(value);ctx.beginPath();ctx.moveTo(left,py);ctx.lineTo(width-right,py);ctx.stroke();ctx.fillText(number(value,state.symbol==='EURUSD'?5:state.symbol==='USDJPY'?3:2),width-right+8,py+3);}
  candles.forEach((c,i)=>{const x=left+(i+.5)*step,up=c.close>=c.open;ctx.strokeStyle=up?'#648264':'#aa7770';ctx.fillStyle=up?'#89a088':'#be958e';ctx.beginPath();ctx.moveTo(x,y(c.high));ctx.lineTo(x,y(c.low));ctx.stroke();ctx.fillRect(x-Math.max(1,step*.56)/2,Math.min(y(c.open),y(c.close)),Math.max(1,step*.56),Math.max(1,Math.abs(y(c.open)-y(c.close))));});
  ctx.fillStyle='#7b8178';[0,Math.floor(candles.length/2),candles.length-1].forEach(i=>{const label=new Intl.DateTimeFormat('en-GB',{timeZone:state.zone,day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(candles[i].time));ctx.fillText(label,Math.min(width-right-85,Math.max(left,left+i*step-25)),height-6);});
  if(state.hover>=0&&state.hover<candles.length){const x=left+(state.hover+.5)*step;ctx.strokeStyle='#5b6756';ctx.setLineDash([3,4]);ctx.beginPath();ctx.moveTo(x,top);ctx.lineTo(x,height-bottom);ctx.stroke();ctx.setLineDash([]);$('candleReadout').textContent=ohlc(candles[state.hover]);}
}
function drawEquity() {
  const surface=canvasContext('equity');if(!surface || !state.data)return;
  const {ctx,width,height}=surface,values=state.data.equity_history.map(s=>s.equity).filter(v=>v!==null&&Number.isFinite(v));
  if(!values.length){ctx.fillStyle='#7b8178';ctx.fillText('Chưa có snapshot equity',10,height/2);return;}
  let lo=Math.min(...values),hi=Math.max(...values);const pad=(hi-lo)*.1 || 1;lo-=pad;hi+=pad;
  ctx.strokeStyle='#eaece7';ctx.beginPath();ctx.moveTo(0,height-15);ctx.lineTo(width,height-15);ctx.stroke();
  ctx.strokeStyle='#6b8664';ctx.lineWidth=1.6;ctx.beginPath();values.forEach((value,i)=>{const x=5+(width-10)*(values.length===1?.5:i/(values.length-1)),y=10+(height-32)*(hi-value)/(hi-lo);if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);if(values.length===1){ctx.arc(x,y,2,0,Math.PI*2);}});ctx.stroke();ctx.fillStyle='#7b8178';ctx.fillText(money(values.at(-1)),7,height-2);
}
$('loginForm').addEventListener('submit',async event=>{
  event.preventDefault();const button=event.currentTarget.querySelector('button');button.disabled=true;$('loginError').textContent='';
  try{await api('/ui/session',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({secret:$('viewerSecret').value})});$('viewerSecret').value='';await refresh();}
  catch(error){$('loginError').textContent=error.status===429?'Quá nhiều lần thử. Đợi 5 phút rồi thử lại.':error.status===503?'Server chưa cấu hình khóa xem dashboard.':'Không đăng nhập được. Kiểm tra khóa chỉ đọc và SSH tunnel.';}
  finally{button.disabled=false;}
});
async function logout(){try{await api('/ui/session',{method:'DELETE'});state.data=null;showLogin();}catch(error){$('networkError').hidden=false;$('networkError').textContent='Chưa đăng xuất được khỏi server. Kiểm tra kết nối rồi thử lại.';}}
$('logout').addEventListener('click',logout);
$('logoutTop').addEventListener('click',logout);
$('refresh').addEventListener('click',refresh);
$('zone').addEventListener('click',()=>{state.zone=state.zone==='UTC'?'Asia/Ho_Chi_Minh':'UTC';$('zone').textContent=state.zone==='UTC'?'UTC':'VN +7';if(state.data)render();});
function selectButtons(id,key,attribute){$(id).addEventListener('click',event=>{const button=event.target.closest('button');if(!button||state.busy)return;state[key]=button.dataset[attribute];state.hover=-1;$(id).querySelectorAll('button').forEach(b=>b.classList.toggle('selected',b===button));if(key==='tab')renderJournal();else refresh();});}
selectButtons('symbols','symbol','symbol');selectButtons('frames','frame','frame');selectButtons('journalTabs','tab','tab');
$('candles').addEventListener('pointermove',event=>{if(!state.data)return;const box=event.currentTarget.getBoundingClientRect();state.hover=Math.max(0,Math.min(state.data.market.candles.length-1,Math.floor((event.clientX-box.left-8)/(box.width-75)*state.data.market.candles.length)));drawCandles();});
$('candles').addEventListener('pointerleave',()=>{state.hover=-1;drawCandles();const last=state.data?.market.candles.at(-1);if(last)$('candleReadout').textContent=ohlc(last);});
new ResizeObserver(()=>{drawCandles();drawEquity();}).observe($('app'));
const navObserver=new IntersectionObserver(entries=>{for(const entry of entries)if(entry.isIntersecting)document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash===`#${entry.target.id}`));},{rootMargin:'-5% 0px -70% 0px'});
['overview','markets','models','risk','activity'].forEach(id=>navObserver.observe($(id)));
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh();});
setInterval(()=>{if(!$('app').hidden)refresh();},15000);
refresh();
