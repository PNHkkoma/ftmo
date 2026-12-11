#ifndef FTMO_TRIAL_MQH
#define FTMO_TRIAL_MQH

// Weekly broker schedule, merged across adjacent midnight intervals. UTC conversion
// uses the already-confirmed broker policy. Holidays are additional backend blocks.
bool BrokerSessionOpen(const string symbol,datetime &closeUtc,const bool forEntry=true) {
   closeUtc=0;
   long mode=SymbolInfoInteger(symbol,SYMBOL_TRADE_MODE);
   if(!TimezoneReady() || mode==SYMBOL_TRADE_MODE_DISABLED || (forEntry && mode!=SYMBOL_TRADE_MODE_FULL)) return false;
   datetime now=TimeTradeServer(); MqlDateTime day; TimeToStruct(now,day);
   day.hour=0; day.min=0; day.sec=0; datetime midnight=StructToTime(day),until=0;
   for(int offset=-1;offset<=8;offset++) {
      datetime base=midnight+offset*86400; MqlDateTime d; TimeToStruct(base,d);
      for(uint index=0;index<20;index++) {
         datetime a,b; if(!SymbolInfoSessionTrade(symbol,(ENUM_DAY_OF_WEEK)d.day_of_week,index,a,b)) break;
         long start=(long)a%86400,end=(long)b%86400;
         if(end<=start) end+=86400;
         datetime first=(datetime)((long)base+start),last=(datetime)((long)base+end);
         if(first<=now && now<last) until=until>last?until:last;
         else if(until>0 && first<=until && last>until) until=last;
         else if(until>0 && first>until) { closeUtc=BrokerUtc(until); return closeUtc>TimeGMT(); }
      }
   }
   if(until<=now) return false;
   closeUtc=BrokerUtc(until); return closeUtc>TimeGMT();
}

bool ClaimEntryBar(const string symbol,const datetime closedUtc) {
   string key="FTMO_BAR_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+"_"+symbol;
   if(GlobalVariableCheck(key) && GlobalVariableGet(key)>=(double)closedUtc) return false;
   if(GlobalVariableSet(key,(double)closedUtc)==0) return false;
   GlobalVariablesFlush(); return true;
}

// Account-specific durable rolling-24h request budget. 80 entries/100 total leaves
// 20 requests reserved for closes. One exclusive master EA; no parallel manual EAs.
bool ClaimBrokerRequest(const bool closing) {
   string path="ftmo_requests_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+".txt";
   int file=FileOpen(path,FILE_READ|FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) return false;
   datetime now=TimeGMT(),latest=0; int total=0;
   while(!FileIsEnding(file)) {
      string line=FileReadString(file); if(line=="") continue;
      datetime stamp=(datetime)StringToInteger(line);
      if(stamp<=0 || stamp>now+5) { FileClose(file); return false; }
      if(stamp>now-86400) { total++; latest=latest>stamp?latest:stamp; }
   }
   if(total>=(closing?100:80) || (!closing && latest>0 && now-latest<30)) { FileClose(file); return false; }
   FileSeek(file,0,SEEK_END); uint written=FileWrite(file,IntegerToString((long)now)); FileFlush(file); FileClose(file);
   return written>0;
}

bool SafePositionClose(const ulong ticket) {
   if(!PositionSelectByTicket(ticket)) return false;
   string key="FTMO_CLOSE_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+"_"+IntegerToString((long)ticket);
   if(GlobalVariableCheck(key) && GlobalVariableGet(key)>TimeGMT()) return false;
   // Persist backoff before attempting; no tight loop after a restart or timeout.
   double failures=GlobalVariableCheck(key+"_N")?GlobalVariableGet(key+"_N"):0;
   GlobalVariableSet(key,(double)(TimeGMT()+(int)MathMin(3600,60*MathPow(2,MathMin(failures,6)))));
   GlobalVariableSet(key+"_N",failures+1); GlobalVariablesFlush();
   datetime closeUtc=0;
   if(!BrokerSessionOpen(PositionGetString(POSITION_SYMBOL),closeUtc,false) || !ClaimBrokerRequest(true)) return false;
   bool sent=trade.PositionClose(ticket);
   if(sent && trade.ResultRetcode()==TRADE_RETCODE_DONE) {
      GlobalVariableDel(key); GlobalVariableDel(key+"_N"); GlobalVariablesFlush();
   }
   return sent;
}

void ExportContractObservations() {
   string json=StringFormat("{\"timestamp_utc\":\"%s\",\"btc_cost_model_confirmed\":%s,"
      "\"btc_commission_rate_per_side\":%.8f,\"symbols\":[",FtmoIsoUtc(TimeGMT()),
      BtcCostModelConfirmed?"true":"false",BtcCommissionRatePerSide);
   for(int i=0;i<ArraySize(trackedSymbols);i++) {
      string s=trackedSymbols[i]; if(i>0) json+=",";
      MqlTick tick; SymbolInfoTick(s,tick); datetime end=0; bool open=BrokerSessionOpen(s,end);
      double loss=0; bool calculated=tick.ask>100 && OrderCalcProfit(ORDER_TYPE_BUY,s,1,tick.ask,tick.ask-100,loss);
      double size=s=="BTCUSD" && tick.ask>50?CalculateVolume(s,ORDER_TYPE_BUY,0.02,tick.ask,tick.ask-50):0;
      json+=StringFormat("{\"risk_test_lot_50usd_sl\":%.8f,\"symbol\":\"%s\",\"bid\":%.8f,\"ask\":%.8f,\"tick_utc\":\"%s\",\"point\":%.8f,\"tick_size\":%.8f,"
         "\"contract_size\":%.8f,\"volume_min\":%.8f,\"volume_step\":%.8f,\"stops_level\":%I64d,\"session_open\":%s,"
         "\"session_close_utc\":\"%s\",\"loss_per_lot_100usd_move\":%.8f,\"profit_calc_ok\":%s,\"sessions\":[",
         size,s,tick.bid,tick.ask,FtmoIsoUtc(BrokerUtc(tick.time)),SymbolInfoDouble(s,SYMBOL_POINT),
         SymbolInfoDouble(s,SYMBOL_TRADE_TICK_SIZE),SymbolInfoDouble(s,SYMBOL_TRADE_CONTRACT_SIZE),
         SymbolInfoDouble(s,SYMBOL_VOLUME_MIN),SymbolInfoDouble(s,SYMBOL_VOLUME_STEP),SymbolInfoInteger(s,SYMBOL_TRADE_STOPS_LEVEL),
         open?"true":"false",FtmoIsoUtc(end),loss,calculated?"true":"false");
      int count=0;
      for(int d=0;d<7;d++) for(uint index=0;index<20;index++) {
         datetime a,b; if(!SymbolInfoSessionTrade(s,(ENUM_DAY_OF_WEEK)d,index,a,b)) break;
         if(count++>0) json+=",";
         json+=StringFormat("{\"day\":%d,\"from_seconds\":%I64d,\"to_seconds\":%I64d}",d,(long)a,(long)b);
      }
      json+="]}";
   }
   json+="]}";
   string path="ftmo_history\\contracts.json",temp=path+".part";
   int file=FileOpen(temp,FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return;
   FileWriteString(file,json); FileFlush(file); FileClose(file);
   FileMove(temp,FILE_COMMON,path,FILE_COMMON|FILE_REWRITE);
}
#endif
