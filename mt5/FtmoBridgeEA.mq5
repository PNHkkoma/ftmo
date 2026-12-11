#property strict
#property version "2.20"
#include <Trade/Trade.mqh>
#include "FtmoCommon.mqh"

input string BackendUrl="http://127.0.0.1:8000";
input string ApiSharedSecret="CHANGE_ME";
input string TradeHmacSecret="CHANGE_ME";
input string InputSymbols="XAUUSD,USDJPY,EURUSD";
input bool DemoOnly=true;
input bool ExecutionEnabled=false;
input bool PullbackDemoEnabled=false;
input bool PullbackWaiveTradeCounts=false;
input string ExecutionMode="DRY_RUN";
input string AllowedAccounts="";
input string AccountStage="FREE_TRIAL";
input string AccountType="SWING";
input double InitialBalance=0.0;
input string BrokerTimeZone="UNCONFIRMED";
input bool BrokerTimezoneConfirmed=false;
input int BrokerFixedUtcOffsetMinutes=0;
input double HardRiskCapPct=0.20;
input double LocalDailyStopPct=0.60;
input double LocalTotalDrawdownStopPct=3.00;
input double MaxSpreadPipsEURUSD=1.5;
input double MaxSpreadPipsUSDJPY=2.0;
input double MaxSpreadPipsXAUUSD=3.0;
input double MaxSpreadPipsBTCUSD=50.0;
input bool BtcRuleTrialEnabled=false;
input bool BtcCostModelConfirmed=false;
input double BtcCommissionRatePerSide=0.0004;
input bool XauRuleTrialEnabled=false;
input bool XauCostModelConfirmed=false;
// Reserve 5 bps/side: deliberately above FTMO's last published 0.7 bps
// Metals CFD schedule. This is a risk reserve, not a claim about a fill.
input double XauCommissionRatePerSideReserve=0.00005;
// EURUSD and USDJPY use the broker's OrderCalcProfit for price risk.  This
// reserve holds back part of the small demo budget for spread, slippage and
// commission uncertainty rather than claiming a broker-specific fee schedule.
input bool FxRuleTrialEnabled=false;
input bool FxCostReserveConfirmed=false;
input double FxTrialSizingReservePct=0.25;
// One-shot, operator-reviewed recovery only. It never runs unless explicitly set
// in the private chart profile after positions, orders, deals and queues match.
input bool ReviewedEntryLockRecovery=false;
// An entry mutex belongs to a running EA only.  After a terminal restart it is
// therefore orphaned if there is no position, pending order, pending-entry
// evidence, or durable execution report.  Recovering that narrow state avoids
// turning one safe local rejection into a multi-hour backend lease outage.
input bool AutoRecoverOrphanEntryLock=true;
input int SignalTtlSeconds=60;
input int MaxTickAgeSeconds=120;
input int BarCloseSettleSeconds=3;
input int MaxHoldMinutes=480;
input int AbsoluteMaxHoldMinutes=720;
input bool HistoryExportEnabled=true;
input int HistoryBarsPerTimeframe=100000;
input int HistoryExportIntervalSeconds=3600;
input bool NewsExportEnabled=true;
input int NewsExportIntervalSeconds=3600;
input ulong MagicNumber=26082501;

CTrade trade;
string trackedSymbols[];
datetime lastClosedM15[];
datetime lastSymbolAttempt[];
datetime lastHeartbeat=0,lastDiagnostic=0,lastExportCycle=0,lastNewsExport=0,lastNewsAttempt=0;
int exportIndex=0,exportFailures=0;
int lastHttpError=0;
string accountLockName="";
double accountLockToken=0;
string masterLockName="";
double masterLockToken=0;
#include "FtmoTrial.mqh"
#include "FtmoPending.mqh"

bool PendingEntryQueueEmpty() {
   string path=PendingEntriesPath(); if(!FileIsExist(path,FILE_COMMON)) return true;
   int file=FileOpen(path,FILE_READ|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return false;
   while(!FileIsEnding(file)) {
      string line=FileReadString(file); StringTrimLeft(line); StringTrimRight(line);
      if(StringLen(line)>0) { FileClose(file); return false; }
   }
   FileClose(file); return true;
}
bool PendingReportQueueEmpty() {
   string path="ftmo_reports_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+".jsonl";
   if(!FileIsExist(path,FILE_COMMON)) return true;
   int file=FileOpen(path,FILE_READ|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) return false;
   while(!FileIsEnding(file)) {
      string line=FileReadString(file); StringTrimLeft(line); StringTrimRight(line);
      if(StringLen(line)>0) { FileClose(file); return false; }
   }
   FileClose(file); return true;
}
bool RecoverReviewedEntryLock() {
   double held=GlobalVariableGet(accountLockName);
   if(held==0) return true;
   if(!ReviewedEntryLockRecovery && !AutoRecoverOrphanEntryLock) return true;
   if(PositionsTotal()!=0 || OrdersTotal()!=0 || !PendingEntryQueueEmpty() || !PendingReportQueueEmpty()) {
      Print("INIT_REJECT ENTRY_LOCK_RECOVERY_REQUIRES_RECONCILIATION"); return false;
   }
   GlobalVariableSet(accountLockName,0); GlobalVariablesFlush();
   Print(ReviewedEntryLockRecovery?"REVIEWED_ENTRY_LOCK_RELEASED token=":"ORPHAN_ENTRY_LOCK_AUTO_RELEASED token=",DoubleToString(held,0));
   return true;
}

bool IsDemoAccount() {
   return (ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_DEMO;
}
bool AccountAllowlisted() {
   string accounts=AllowedAccounts; StringReplace(accounts," ","");
   return StringFind(","+accounts+",",","+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+",")>=0;
}
bool IsRuleTrialSymbol(const string symbol) {
   if(PullbackDemoEnabled) return symbol=="BTCUSD" || symbol=="XAUUSD" || symbol=="EURUSD" || symbol=="USDJPY";
   return (symbol=="BTCUSD" && BtcRuleTrialEnabled) || (symbol=="XAUUSD" && XauRuleTrialEnabled) ||
      ((symbol=="EURUSD" || symbol=="USDJPY") && FxRuleTrialEnabled);
}
bool RuleTrialCostsReady(const string symbol) {
   if(PullbackDemoEnabled) {
      if(symbol=="BTCUSD") return BtcCommissionRatePerSide>=0.0004;
      if(symbol=="XAUUSD") return XauCommissionRatePerSideReserve>=0.00005;
      return (symbol=="EURUSD" || symbol=="USDJPY") && FxTrialSizingReservePct>=0.25 && FxTrialSizingReservePct<=0.50;
   }
   if(symbol=="BTCUSD") return BtcCostModelConfirmed && BtcCommissionRatePerSide>=0.0004;
   if(symbol=="XAUUSD") return XauCostModelConfirmed && XauCommissionRatePerSideReserve>=0.00005;
   if(symbol=="EURUSD" || symbol=="USDJPY") return FxCostReserveConfirmed &&
      FxTrialSizingReservePct>=0.25 && FxTrialSizingReservePct<=0.50;
   return false;
}
bool IsRuleTrialInstruction(const string symbol,const string json) {
   return (symbol=="BTCUSD" && BtcRuleTrialEnabled && JsonString(json,"strategy_version")=="btc-rule-trial-v1") ||
      (symbol=="XAUUSD" && XauRuleTrialEnabled && JsonString(json,"strategy_version")=="xau-rule-trial-v1") ||
      ((symbol=="EURUSD" || symbol=="USDJPY") && FxRuleTrialEnabled &&
       JsonString(json,"strategy_version")=="fx-rule-trial-v1");
}
bool ExecutionSafetyEnabled() {
   if(PullbackDemoEnabled && (AccountInfoInteger(ACCOUNT_LOGIN)!=1515383827 || AccountInfoString(ACCOUNT_SERVER)!="FTMO-Demo" ||
      AccountInfoString(ACCOUNT_CURRENCY)!="USD" || !AccountInfoInteger(ACCOUNT_TRADE_ALLOWED))) return false;
   return DemoOnly && IsDemoAccount() && ExecutionEnabled && ExecutionMode=="DEMO_AUTO" &&
      AccountAllowlisted() && (AccountStage=="FREE_TRIAL" || AccountStage=="DEMO") && InitialBalance>0 &&
      AccountInfoDouble(ACCOUNT_CREDIT)==0 && TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) &&
      MQLInfoInteger(MQL_TRADE_ALLOWED) && AccountInfoInteger(ACCOUNT_TRADE_EXPERT);
}
bool TimezoneReady() {
   if(!FtmoTimezoneValid(BrokerTimeZone,BrokerTimezoneConfirmed,BrokerFixedUtcOffsetMinutes)) return false;
   datetime server=TimeTradeServer(),utc=TimeGMT();
   return server>0 && MathAbs((double)(server-utc-FtmoBrokerOffset(utc,BrokerTimeZone,BrokerFixedUtcOffsetMinutes)))<=120;
}
datetime BrokerUtc(const datetime value) {
   return FtmoBrokerToUtc(value,BrokerTimeZone,BrokerTimezoneConfirmed,BrokerFixedUtcOffsetMinutes);
}
double SpreadLimit(const string symbol) {
   if(symbol=="BTCUSD") return MaxSpreadPipsBTCUSD;
   if(symbol=="XAUUSD") return MaxSpreadPipsXAUUSD;
   if(symbol=="USDJPY") return MaxSpreadPipsUSDJPY;
   return MaxSpreadPipsEURUSD;
}
bool FreshTick(const string symbol,MqlTick &tick) {
   if(!SymbolInfoTick(symbol,tick) || tick.bid<=0 || tick.ask<tick.bid || !TimezoneReady()) return false;
   datetime utc=BrokerUtc(tick.time); long age=(long)(TimeGMT()-utc);
   return utc>0 && age>=-5 && age<=MaxTickAgeSeconds && (tick.ask-tick.bid)/FtmoPipSize(symbol)<=SpreadLimit(symbol);
}
int PostJson(const string endpoint,const string body,string &response,const string extraHeaders="") {
   char data[],received[];
   response=""; lastHttpError=0;
   ResetLastError();
   int encoded=StringToCharArray(body,data,0,WHOLE_ARRAY,CP_UTF8);
   if(encoded<=1 || ArrayResize(data,encoded-1)!=encoded-1) {
      lastHttpError=GetLastError(); Print("HTTP_PAYLOAD_ENCODING_FAILED endpoint=",endpoint," error=",lastHttpError); return -1;
   }
   string responseHeaders;
   ResetLastError();
   int status=WebRequest("POST",BackendUrl+endpoint,
      "Content-Type: application/json\r\nX-Bot-Secret: "+ApiSharedSecret+"\r\n"+extraHeaders,
      5000,data,received,responseHeaders);
   // Decoding an empty response array itself can set 4006 and mask the network error.
   lastHttpError=GetLastError();
   if(ArraySize(received)>0) response=CharArrayToString(received,0,ArraySize(received),CP_UTF8);
   if(status<0) Print("HTTP_TRANSPORT_FAILED endpoint=",endpoint," error=",lastHttpError," payload_bytes=",ArraySize(data)," response_bytes=",ArraySize(received));
   return status;
}
string JsonString(const string json,const string key) {
   string marker="\""+key+"\":"; int start=StringFind(json,marker);
   if(start<0) return "";
   start+=StringLen(marker); while(StringSubstr(json,start,1)==" ") start++;
   if(StringSubstr(json,start,1)!="\"") return "";
   start++; int finish=StringFind(json,"\"",start);
   return finish<0?"":StringSubstr(json,start,finish-start);
}
double JsonNumber(const string json,const string key) {
   string marker="\""+key+"\":"; int start=StringFind(json,marker);
   if(start<0) return 0;
   start+=StringLen(marker); int finish=start;
   while(finish<StringLen(json) && StringSubstr(json,finish,1)!="," && StringSubstr(json,finish,1)!="}") finish++;
   return StringToDouble(StringSubstr(json,start,finish-start));
}
bool JsonBool(const string json,const string key) {
   string marker="\""+key+"\":"; int start=StringFind(json,marker);
   if(start<0) return false;
   start+=StringLen(marker); while(StringSubstr(json,start,1)==" ") start++;
   return StringSubstr(json,start,4)=="true";
}
bool Sha256(uchar &data[],uchar &digest[]) {
   uchar empty[]; return CryptEncode(CRYPT_HASH_SHA256,data,empty,digest)==32;
}
string HmacSha256(const string message,const string secret) {
   uchar original[],data[],key[],inner[],outer[],hashed[],innerHash[],finalHash[];
   StringToCharArray(secret,original,0,StringLen(secret),CP_UTF8);
   StringToCharArray(message,data,0,StringLen(message),CP_UTF8);
   if(ArraySize(original)>64) { if(!Sha256(original,hashed)) return ""; ArrayCopy(original,hashed); ArrayResize(original,32); }
   ArrayResize(key,64); ArrayInitialize(key,0); ArrayCopy(key,original,0,0,ArraySize(original));
   ArrayResize(inner,64+ArraySize(data)); ArrayResize(outer,96);
   for(int i=0;i<64;i++) { inner[i]=(uchar)(key[i]^0x36); outer[i]=(uchar)(key[i]^0x5c); }
   ArrayCopy(inner,data,64); if(!Sha256(inner,innerHash)) return "";
   ArrayCopy(outer,innerHash,64); if(!Sha256(outer,finalHash)) return "";
   string hex=""; for(int i=0;i<32;i++) hex+=StringFormat("%02x",finalHash[i]);
   return hex;
}
bool BridgeSelfTests() {
   if(HmacSha256("The quick brown fox jumps over the lazy dog","key")!=
      "f7bc83f430538424b13298e6aa6fb143ef4d59a14946175997479dbc2d1a3cd8") return false;
   if(FtmoBrokerToUtc(D'2026.03.09 12:00',"FTMO_NY_CLOSE",true,0)!=D'2026.03.09 09:00') return false;
   if(FtmoBrokerToUtc(D'2026.03.09 12:00',"EU_EET_EEST",true,0)!=D'2026.03.09 10:00') return false;
   if(FtmoBrokerToUtc(D'2026.11.01 08:30',"FTMO_NY_CLOSE",true,0)!=0) return false;
   if(FtmoBrokerToUtc(D'2026.03.08 09:30',"FTMO_NY_CLOSE",true,0)!=0) return false;
   if(FtmoBrokerToUtc(D'2026.10.25 03:30',"EU_EET_EEST",true,0)!=0) return false;
   if(FtmoPraguePeriodStartUtc(D'2026.03.29 12:00',false)!=D'2026.03.28 23:00') return false;
   if(FtmoPraguePeriodStartUtc(D'2026.03.29 12:00',true)!=D'2026.03.22 23:00') return false;
   return true;
}
string BarsJson(const string symbol,const ENUM_TIMEFRAMES timeframe,const int count) {
   // Offline BTC research omits historical broker times that cannot map uniquely to UTC.
   // Apply the same rule only to non-executing research; never infer a tradable time.
   bool research=(symbol=="BTCUSD" && !ExecutionEnabled && (ExecutionMode=="SHADOW" || ExecutionMode=="DRY_RUN"));
   // Match the research window by excluding an old fall-back bar. Both adjacent
   // H4 anchors must be unambiguous and span the actual nine-hour UTC interval.
   bool historicalFold=PullbackDemoEnabled && symbol=="BTCUSD" && timeframe==PERIOD_H4 && BrokerTimeZone=="FTMO_NY_CLOSE";
   int tolerance=research ? count/100 : (historicalFold ? 1 : 0);
   MqlRates rates[];
   int copied=CopyRates(symbol,timeframe,1,count+tolerance,rates);
   if(copied<count || !SeriesInfoInteger(symbol,timeframe,SERIES_SYNCHRONIZED)) return "";
   int begin=copied, usable=0, skipped=0;
   while(begin>0 && usable<count) {
      begin--;
      if(BrokerUtc(rates[begin].time)==0) {
         if(begin==copied-1 || ++skipped>tolerance) return "";
         if(historicalFold) {
            if(begin==0 || rates[copied-1].time-rates[begin].time<7*86400) return "";
            datetime before=BrokerUtc(rates[begin-1].time),after=BrokerUtc(rates[begin+1].time);
            if(before<=0 || after-before!=9*3600 || rates[begin].time-rates[begin-1].time!=4*3600 ||
               rates[begin+1].time-rates[begin].time!=4*3600) return "";
         }
      } else usable++;
   }
   if(usable!=count) return "";
   string json="["; datetime previous=0;
   for(int i=begin;i<copied;i++) {
      datetime utc=BrokerUtc(rates[i].time);
      if(utc==0 && (research || historicalFold)) continue;
      if(utc<=previous || utc+PeriodSeconds(timeframe)>TimeGMT()) return "";
      if(previous!=0) json+=",";
      json+=StringFormat("{\"time\":\"%s\",\"open\":%.10f,\"high\":%.10f,\"low\":%.10f,\"close\":%.10f,\"tick_volume\":%I64u}",
         FtmoIsoUtc(utc),rates[i].open,rates[i].high,rates[i].low,rates[i].close,rates[i].tick_volume);
      previous=utc;
   }
   return json+"]";
}
void SendHeartbeat() {
   ExportContractObservations();
   ExportDemoDealAudit();
   string response;
   string body=StringFormat("{\"account\":\"%I64d\",\"timestamp_utc\":\"%s\",\"execution_mode\":\"%s\",\"ea_version\":\"2.10-multi\",\"is_demo\":%s,\"terminal_connected\":%s}",
      AccountInfoInteger(ACCOUNT_LOGIN),FtmoIsoUtc(TimeGMT()),FtmoEscape(ExecutionMode),IsDemoAccount()?"true":"false",
      TerminalInfoInteger(TERMINAL_CONNECTED)?"true":"false");
   string observation=MonitoringJson();
   if(observation!="") body=StringSubstr(body,0,StringLen(body)-1)+",\"observation\":"+observation+"}";
   int status=PostJson("/v1/market-data/heartbeat",body,response);
   if(status!=202) Print("HEARTBEAT_FAILED HTTP=",status," transport_error=",lastHttpError);
   lastHeartbeat=TimeGMT();
}
bool SendBars(const string symbol,const string label,const string bars) {
   string response;
   return PostJson("/v1/market-data/bars","{\"symbol\":\""+symbol+"\",\"timeframe\":\""+label+
      "\",\"source\":\"MT5_CONFIRMED_UTC\",\"bars\":"+bars+"}",response)==200;
}
bool HistoryStats(const datetime utcFrom,double &realized,double &commissions,double &swaps,int &entries) {
   realized=0; commissions=0; swaps=0; entries=0;
   if(!HistorySelect(FtmoUtcToBroker(utcFrom,BrokerTimeZone,BrokerFixedUtcOffsetMinutes),TimeCurrent())) return false;
   ulong entryOrders[];
   for(int i=0;i<HistoryDealsTotal();i++) {
      ulong ticket=HistoryDealGetTicket(i);
      ENUM_DEAL_TYPE type=(ENUM_DEAL_TYPE)HistoryDealGetInteger(ticket,DEAL_TYPE);
      if(ticket==0 || (type!=DEAL_TYPE_BUY && type!=DEAL_TYPE_SELL)) continue;
      realized+=HistoryDealGetDouble(ticket,DEAL_PROFIT);
      commissions+=HistoryDealGetDouble(ticket,DEAL_COMMISSION)+HistoryDealGetDouble(ticket,DEAL_FEE);
      swaps+=HistoryDealGetDouble(ticket,DEAL_SWAP);
      ENUM_DEAL_ENTRY entry=(ENUM_DEAL_ENTRY)HistoryDealGetInteger(ticket,DEAL_ENTRY);
      if(entry==DEAL_ENTRY_IN || entry==DEAL_ENTRY_INOUT) {
         ulong order=HistoryDealGetInteger(ticket,DEAL_ORDER); bool seen=false;
         for(int j=0;j<ArraySize(entryOrders);j++) if(entryOrders[j]==order) { seen=true; break; }
         if(!seen) { ArrayResize(entryOrders,entries+1); entryOrders[entries++]=order; }
      }
   }
   return true;
}
bool LossHistory(const datetime dayUtc,int &dayLosses,int &globalLosses,datetime &lastLoss,datetime &lastEntry) {
   dayLosses=0; globalLosses=0; lastLoss=0; lastEntry=0;
   if(!HistorySelect(0,TimeCurrent())) return false;
   ulong ids[]; double nets[]; datetime closed[];
   for(int i=0;i<HistoryDealsTotal();i++) {
      ulong ticket=HistoryDealGetTicket(i);
      ENUM_DEAL_TYPE type=(ENUM_DEAL_TYPE)HistoryDealGetInteger(ticket,DEAL_TYPE);
      if(ticket==0 || (type!=DEAL_TYPE_BUY && type!=DEAL_TYPE_SELL)) continue;
      ulong id=HistoryDealGetInteger(ticket,DEAL_POSITION_ID); if(id==0) continue;
      int index=-1;
      for(int j=0;j<ArraySize(ids);j++) if(ids[j]==id) { index=j; break; }
      if(index<0) { index=ArraySize(ids); ArrayResize(ids,index+1); ArrayResize(nets,index+1); ArrayResize(closed,index+1); ids[index]=id; nets[index]=0; closed[index]=0; }
      nets[index]+=HistoryDealGetDouble(ticket,DEAL_PROFIT)+HistoryDealGetDouble(ticket,DEAL_COMMISSION)+HistoryDealGetDouble(ticket,DEAL_SWAP)+HistoryDealGetDouble(ticket,DEAL_FEE);
      ENUM_DEAL_ENTRY entry=(ENUM_DEAL_ENTRY)HistoryDealGetInteger(ticket,DEAL_ENTRY);
      datetime utc=BrokerUtc((datetime)HistoryDealGetInteger(ticket,DEAL_TIME));
      if(utc==0) return false;
      if(entry==DEAL_ENTRY_IN || entry==DEAL_ENTRY_INOUT) lastEntry=(datetime)MathMax((double)lastEntry,(double)utc);
      if(entry==DEAL_ENTRY_OUT || entry==DEAL_ENTRY_OUT_BY || entry==DEAL_ENTRY_INOUT) closed[index]=utc;
   }
   for(int i=0;i<ArraySize(ids);i++) for(int j=i+1;j<ArraySize(ids);j++) if(closed[j]>closed[i]) {
      datetime t=closed[i]; closed[i]=closed[j]; closed[j]=t;
      double n=nets[i]; nets[i]=nets[j]; nets[j]=n;
   }
   bool globalStopped=false,dayStopped=false;
   for(int i=0;i<ArraySize(ids);i++) {
      if(closed[i]==0) continue;
      if(nets[i]>0) { globalStopped=true; if(closed[i]>=dayUtc) dayStopped=true; }
      if(nets[i]<0) {
         if(lastLoss==0) lastLoss=closed[i];
         if(!globalStopped) globalLosses++;
         if(closed[i]>=dayUtc && !dayStopped) dayLosses++;
      }
   }
   return true;
}
// Read-only observations: these never call ExecuteInstruction or relax a trading guard.
string MonitoringJson() {
   if(!TimezoneReady() || InitialBalance<=0) return "";
   datetime dayUtc=FtmoPraguePeriodStartUtc(TimeGMT(),false),weekUtc=FtmoPraguePeriodStartUtc(TimeGMT(),true);
   double dayPnl,dayFees,daySwaps,weekPnl,weekFees,weekSwaps; int dayTrades,weekTrades;
   bool history=HistoryStats(dayUtc,dayPnl,dayFees,daySwaps,dayTrades) &&
      HistoryStats(weekUtc,weekPnl,weekFees,weekSwaps,weekTrades);
   string quotes="[",positions="["; int quoteCount=0,positionCount=0;
   for(int i=0;i<ArraySize(trackedSymbols);i++) {
      MqlTick tick; string symbol=trackedSymbols[i];
      if(!SymbolInfoTick(symbol,tick) || tick.bid<=0 || tick.ask<tick.bid) continue;
      datetime utc=BrokerUtc(tick.time); if(utc<=0) continue;
      if(quoteCount++>0) quotes+=",";
      datetime sessionEnd=0; bool sessionOpen=BrokerSessionOpen(symbol,sessionEnd);
      quotes+=StringFormat("{\"symbol\":\"%s\",\"bid\":%.10f,\"ask\":%.10f,\"timestamp_utc\":\"%s\",\"session_open\":%s,\"session_close_utc\":%s}",
         FtmoEscape(symbol),tick.bid,tick.ask,FtmoIsoUtc(utc),sessionOpen?"true":"false",
         sessionEnd>0?"\""+FtmoIsoUtc(sessionEnd)+"\"":"null");
   }
   for(int i=0;i<PositionsTotal() && positionCount<100;i++) {
      ulong ticket=PositionGetTicket(i); if(ticket==0) continue;
      if(positionCount++>0) positions+=",";
      positions+=StringFormat("{\"ticket\":\"%I64u\",\"symbol\":\"%s\",\"side\":\"%s\",\"volume\":%.8f,"
         "\"entry\":%.10f,\"sl\":%.10f,\"tp\":%.10f,\"profit\":%.8f,\"swap\":%.8f}",ticket,
         FtmoEscape(PositionGetString(POSITION_SYMBOL)),PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY?"BUY":"SELL",
         PositionGetDouble(POSITION_VOLUME),PositionGetDouble(POSITION_PRICE_OPEN),PositionGetDouble(POSITION_SL),
         PositionGetDouble(POSITION_TP),PositionGetDouble(POSITION_PROFIT),PositionGetDouble(POSITION_SWAP));
   }
   return StringFormat("{\"balance\":%.8f,\"equity\":%.8f,\"initial_balance\":%.8f,\"currency\":\"%s\","
      "\"server\":\"%s\",\"leverage\":%I64d,\"free_margin\":%.8f,\"history_available\":%s,"
      "\"realized_pnl_today\":%s,\"commissions_today\":%s,\"swaps_today\":%s,\"realized_pnl_week\":%s,"
      "\"trades_today\":%s,\"trades_week\":%s,\"positions_count\":%d,\"pending_orders_count\":%d,"
      "\"algo_enabled\":%s,\"ea_execution_enabled\":%s,\"trade_counts_waived\":%s,\"daily_target_reached\":%s,\"broker_timezone_confirmed\":true,\"quotes\":%s],\"positions\":%s]}",
      AccountInfoDouble(ACCOUNT_BALANCE),AccountInfoDouble(ACCOUNT_EQUITY),InitialBalance,
      FtmoEscape(AccountInfoString(ACCOUNT_CURRENCY)),FtmoEscape(AccountInfoString(ACCOUNT_SERVER)),
      AccountInfoInteger(ACCOUNT_LEVERAGE),AccountInfoDouble(ACCOUNT_MARGIN_FREE),history?"true":"false",
      history?DoubleToString(dayPnl,8):"null",history?DoubleToString(dayFees,8):"null",
      history?DoubleToString(daySwaps,8):"null",history?DoubleToString(weekPnl+weekFees+weekSwaps,8):"null",
      history?IntegerToString(dayTrades):"null",history?IntegerToString(weekTrades):"null",PositionsTotal(),OrdersTotal(),
      (TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED))?"true":"false",
      ExecutionEnabled?"true":"false",PullbackWaiveTradeCounts?"true":"false",DemoDailyGate()==1?"true":"false",quotes,positions);
}
bool ClaimAttempt(const string signalId) {
   string path="ftmo_attempts_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+".txt";
   int file=FileOpen(path,FILE_READ|FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) return false;
   while(!FileIsEnding(file)) if(FileReadString(file)==signalId) { FileClose(file); return false; }
   FileSeek(file,0,SEEK_END); uint written=FileWrite(file,signalId); FileFlush(file); FileClose(file);
   return written>0;
}
// Latch a daily threshold observed on any chart tick or timer, even when a position is open.
int DemoDailyGate() {
   if(!PullbackDemoEnabled || !PullbackWaiveTradeCounts) return 0;
   if(!TerminalInfoInteger(TERMINAL_CONNECTED) || !TimezoneReady() || InitialBalance<=0) return -1;
   datetime now=TimeGMT(), day=FtmoPraguePeriodStartUtc(now,false);
   if(day<=0) return -1;
   static datetime cachedDay=0, sampled=0, locked=0;
   static double cachedBalance=0, realizedNet=0;
   if(locked==day) return 1;
   string key="FTMO_DAY_TARGET_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN));
   if(cachedDay!=day && GlobalVariableCheck(key) && (datetime)GlobalVariableGet(key)==day) {
      locked=day; return 1;
   }
   double balance=AccountInfoDouble(ACCOUNT_BALANCE);
   if(cachedDay!=day || balance!=cachedBalance || now-sampled>=5) {
      double pnl,fees,swaps; int entries;
      if(!HistoryStats(day,pnl,fees,swaps,entries)) return -1;
      realizedNet=pnl+fees+swaps; cachedDay=day; cachedBalance=balance; sampled=now;
   }
   double net=realizedNet+AccountInfoDouble(ACCOUNT_EQUITY)-balance;
   if(net<=-InitialBalance*LocalDailyStopPct/100 || net>=InitialBalance*0.006) {
      locked=day; GlobalVariableSet(key,(double)day); GlobalVariablesFlush();
      Print("DEMO_DAILY_TARGET_REACHED net=",net); return 1;
   }
   return 0;
}
void OnTick() { if(PullbackWaiveTradeCounts) DemoDailyGate(); }
bool LocalAccountEntryAllowed(const string symbol) {
   if(DemoDailyGate()!=0) return false;
   if(InitialBalance<=0 || PositionsTotal()>0 || OrdersTotal()>0) return false;
   datetime dayUtc=FtmoPraguePeriodStartUtc(TimeGMT(),false),weekUtc=FtmoPraguePeriodStartUtc(TimeGMT(),true);
   double dayPnl,dayCommission,daySwaps,weekPnl,weekCommission,weekSwaps; int dayTrades,weekTrades;
   if(!HistoryStats(dayUtc,dayPnl,dayCommission,daySwaps,dayTrades) ||
      !HistoryStats(weekUtc,weekPnl,weekCommission,weekSwaps,weekTrades)) return false;
   double floating=AccountInfoDouble(ACCOUNT_EQUITY)-AccountInfoDouble(ACCOUNT_BALANCE);
   double dayNet=dayPnl+dayCommission+daySwaps+floating;
   if(dayNet<=-InitialBalance*LocalDailyStopPct/100 || dayNet>=InitialBalance*0.60/100 ||
      weekPnl+weekCommission+weekSwaps+floating<=-InitialBalance*1.25/100 ||
      AccountInfoDouble(ACCOUNT_EQUITY)<=InitialBalance*(1-LocalTotalDrawdownStopPct/100)) return false;
   if(!PullbackWaiveTradeCounts && !(BtcRuleTrialEnabled && symbol=="BTCUSD") && (dayTrades>=2 || weekTrades>=6)) return false;
   int dayLosses,globalLosses; datetime lastLoss,lastEntry;
   if(!LossHistory(dayUtc,dayLosses,globalLosses,lastLoss,lastEntry)) return false;
   if(!PullbackWaiveTradeCounts && (dayLosses>=2 ||
      (globalLosses>=4 && (lastLoss==0 || TimeGMT()-lastLoss<48*3600)))) return false;
   if(lastEntry>0 && TimeGMT()-lastEntry<3600) return false;
   return true;
}
bool AcquireAccountLock() {
   accountLockToken=(double)TimeGMT();
   if(!GlobalVariableSetOnCondition(accountLockName,accountLockToken,0)) return false;
   GlobalVariablesFlush(); return true;
}
void ReleaseAccountLock() {
   if(accountLockToken>0) GlobalVariableSetOnCondition(accountLockName,0,accountLockToken);
   accountLockToken=0;
}
string OutboxPath() { return "ftmo_reports_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+".jsonl"; }
string CloseCandidatesPath() { return "ftmo_closes_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+".txt"; }
bool QueueReport(const string body) {
   int file=FileOpen(OutboxPath(),FILE_READ|FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) { Print("CRITICAL_REPORT_QUEUE_WRITE_FAILED"); return false; }
   FileSeek(file,0,SEEK_END); uint size=FileWrite(file,body); FileFlush(file); FileClose(file);
   return size>0;
}
bool QueueRejectedInstruction(const string signalId,const string side,const string reason) {
   if(signalId=="") return false;
   string body=StringFormat(
      "{\"signal_id\":\"%s\",\"status\":\"REJECTED\",\"side\":\"%s\",\"error_code\":\"%s\",\"timestamp\":\"%s\"}",
      FtmoEscape(signalId),FtmoEscape(side),FtmoEscape(reason),FtmoIsoUtc(TimeGMT()));
   return QueueReport(body);
}
void FlushReports() {
   string path=OutboxPath(); if(!FileIsExist(path,FILE_COMMON)) return;
   int file=FileOpen(path,FILE_READ|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return;
   string pending[]; int attempts=0;
   while(!FileIsEnding(file)) {
      string body=FileReadString(file); if(body=="") continue;
      string response; bool sent=false;
      if(attempts<3) { attempts++; sent=PostJson("/v1/execution-report",body,response)==202; }
      if(!sent) { int size=ArraySize(pending); ArrayResize(pending,size+1); pending[size]=body; }
   }
   FileClose(file); string temporary=path+".part";
   file=FileOpen(temporary,FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return;
   for(int i=0;i<ArraySize(pending);i++) FileWrite(file,pending[i]);
   FileFlush(file); FileClose(file);
   if(!FileMove(temporary,FILE_COMMON,path,FILE_COMMON|FILE_REWRITE)) Print("REPORT_QUEUE_REPLACE_FAILED");
}
double CalculateVolume(const string symbol,const ENUM_ORDER_TYPE type,const double riskPct,const double price,const double sl) {
   double loss=0;
   if(!OrderCalcProfit(type,symbol,1.0,price,sl,loss) || loss>=0) return 0;
   double step=SymbolInfoDouble(symbol,SYMBOL_VOLUME_STEP),minimum=SymbolInfoDouble(symbol,SYMBOL_VOLUME_MIN);
   double maximum=SymbolInfoDouble(symbol,SYMBOL_VOLUME_MAX);
   if(step<=0 || minimum<=0 || maximum<minimum) return 0;
   // Ten percent cash reserve for ordinary costs; market gaps can still exceed it.
   double budget=MathMin(InitialBalance,AccountInfoDouble(ACCOUNT_EQUITY))*riskPct/100.0*0.90;
   if((symbol=="EURUSD" || symbol=="USDJPY") && IsRuleTrialSymbol(symbol)) {
      if(!RuleTrialCostsReady(symbol)) return 0;
      budget*=1.0-FxTrialSizingReservePct;
   }
   double costPerLot=-loss;
   if(symbol=="BTCUSD" || symbol=="XAUUSD") {
      if(!RuleTrialCostsReady(symbol)) return 0;
      // Reserve both sides' notional commission, not merely the entry charge.
      // BTC uses 4 bps/side; XAU reserves 5 bps/side above its published rate.
      double contract=SymbolInfoDouble(symbol,SYMBOL_TRADE_CONTRACT_SIZE);
      if(contract<=0) return 0;
      double rate=symbol=="BTCUSD"?BtcCommissionRatePerSide:XauCommissionRatePerSideReserve;
      costPerLot+=2*MathMax(price,sl)*contract*rate;
   }
   double volume=MathFloor(MathMin(budget/costPerLot,maximum)/step)*step;
   if(volume<minimum) return 0;
   double margin=0;
   if(!OrderCalcMargin(type,symbol,volume,price,margin) || margin>AccountInfoDouble(ACCOUNT_MARGIN_FREE)*0.90) return 0;
   return NormalizeDouble(volume,8);
}
void ExecuteInstruction(const string symbol,const string json,const datetime closedUtc) {
   string side=JsonString(json,"decision"),signalId=JsonString(json,"signal_id");
   if(side!="BUY" && side!="SELL") return;
   string expires=JsonString(json,"expires_at"),parseExpires=expires;
   StringReplace(parseExpires,"T"," "); StringReplace(parseExpires,"Z","");
   datetime expiry=StringToTime(parseExpires),now=TimeGMT();
   double risk=JsonNumber(json,"risk_pct"),stop=JsonNumber(json,"stop_distance_price"),take=JsonNumber(json,"take_profit_distance_price");
   string login=IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN));
   string canonical=signalId+"|"+login+"|"+symbol+"|"+side+"|"+DoubleToString(risk,6)+"|"+DoubleToString(stop,10)+"|"+DoubleToString(take,10)+"|"+expires;
   if(PullbackDemoEnabled) {
      if(JsonString(json,"strategy_version")!="pullback-demo-v1") return;
      canonical+="|pullback-demo-v1";
   }
   string signature=JsonString(json,"trade_signature"),expected=HmacSha256(canonical,TradeHmacSecret);
   if(signalId=="" || signature=="" || expected=="" || signature!=expected || JsonString(json,"execution_mode")!=ExecutionMode) { Print("REJECT SIGNATURE_OR_MODE"); return; }
   if(expiry<=now || expiry>now+SignalTtlSeconds+5 || now-closedUtc-900>SignalTtlSeconds || now<closedUtc+900) {
      Print("REJECT EXPIRED_SIGNAL"); QueueRejectedInstruction(signalId,side,"EXPIRED_SIGNAL"); return;
   }
   if(!ExecutionSafetyEnabled() || !JsonBool(json,"execute_allowed")) {
      Print("NON_EXECUTING_MODE ",symbol," ",side); QueueRejectedInstruction(signalId,side,"NON_EXECUTING_MODE"); return;
   }
   if((BtcRuleTrialEnabled || XauRuleTrialEnabled || FxRuleTrialEnabled) && !IsRuleTrialInstruction(symbol,json)) return;
   if(symbol=="BTCUSD" && !BtcRuleTrialEnabled && !PullbackDemoEnabled) return;
   if(symbol=="XAUUSD" && !XauRuleTrialEnabled && !PullbackDemoEnabled) return;
   if((symbol=="EURUSD" || symbol=="USDJPY") && !FxRuleTrialEnabled && !PullbackDemoEnabled) return;
   if(IsRuleTrialSymbol(symbol) && !RuleTrialCostsReady(symbol)) {
      Print("REJECT TRIAL_COST_CONFIGURATION"); QueueRejectedInstruction(signalId,side,"TRIAL_COST_CONFIGURATION"); return;
   }
   if(!MathIsValidNumber(risk) || risk<=0 || risk>HardRiskCapPct || !MathIsValidNumber(stop) || !MathIsValidNumber(take) || stop<=0 || take<=0) {
      Print("REJECT HARD_RISK_CAP_OR_DISTANCES"); QueueRejectedInstruction(signalId,side,"HARD_RISK_CAP_OR_DISTANCES"); return;
   }
   if(IsRuleTrialSymbol(symbol) && (risk>0.02 || risk*AccountInfoDouble(ACCOUNT_BALANCE)/100>10.000001)) {
      Print("REJECT RULE_TRIAL_CASH_CAP"); QueueRejectedInstruction(signalId,side,"RULE_TRIAL_CASH_CAP"); return;
   }
   if(!AcquireAccountLock()) { Print("REJECT ACCOUNT_ENTRY_LOCK"); QueueRejectedInstruction(signalId,side,"ACCOUNT_ENTRY_LOCK"); return; }
   MqlTick tick;
   datetime sessionEnd=0;
   if(!ExecutionSafetyEnabled()) { ReleaseAccountLock(); QueueRejectedInstruction(signalId,side,"NON_EXECUTING_MODE"); return; }
   if(!LocalAccountEntryAllowed(symbol)) { ReleaseAccountLock(); QueueRejectedInstruction(signalId,side,"LOCAL_ACCOUNT_ENTRY_GUARD"); return; }
   if(!FreshTick(symbol,tick)) { ReleaseAccountLock(); QueueRejectedInstruction(signalId,side,"STALE_QUOTE_OR_SPREAD"); return; }
   if(!BrokerSessionOpen(symbol,sessionEnd) || sessionEnd-TimeGMT()<=7200) {
      ReleaseAccountLock(); QueueRejectedInstruction(signalId,side,"BROKER_SESSION_GUARD"); return;
   }
   string checkResponse,checkBody=StringFormat("{\"account\":\"%s\",\"symbol\":\"%s\"}",login,symbol);
   if(PostJson("/v1/entry-check",checkBody,checkResponse)!=200 || !JsonBool(checkResponse,"entry_allowed")) {
      ReleaseAccountLock(); QueueRejectedInstruction(signalId,side,"BACKEND_ENTRY_CHECK_REJECTED"); return;
   }
   ENUM_ORDER_TYPE type=side=="BUY"?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   double price=side=="BUY"?tick.ask:tick.bid;
   double tickSize=SymbolInfoDouble(symbol,SYMBOL_TRADE_TICK_SIZE),point=SymbolInfoDouble(symbol,SYMBOL_POINT);
   int digits=(int)SymbolInfoInteger(symbol,SYMBOL_DIGITS);
   if(tickSize<=0 || point<=0) { ReleaseAccountLock(); QueueRejectedInstruction(signalId,side,"SYMBOL_TICK_CONFIGURATION"); return; }
   double sl=NormalizeDouble(MathRound((side=="BUY"?price-stop:price+stop)/tickSize)*tickSize,digits);
   double tp=NormalizeDouble(MathRound((side=="BUY"?price+take:price-take)/tickSize)*tickSize,digits);
   double brokerMinimum=SymbolInfoInteger(symbol,SYMBOL_TRADE_STOPS_LEVEL)*point;
   bool geometry=side=="BUY"?(sl<tick.bid && tp>tick.ask && tick.bid-sl>=brokerMinimum && tp-tick.bid>=brokerMinimum):
      (sl>tick.ask && tp<tick.bid && sl-tick.ask>=brokerMinimum && tick.ask-tp>=brokerMinimum);
   double volume=geometry?CalculateVolume(symbol,type,risk,price,sl):0;
   if(volume<=0) { Print("REJECT VOLUME_OR_STOPS"); ReleaseAccountLock(); QueueRejectedInstruction(signalId,side,"VOLUME_OR_STOPS"); return; }
   if(!ClaimAttempt(signalId)) { Print("REJECT DUPLICATE_ATTEMPT"); ReleaseAccountLock(); return; }
   if(!ClaimEntryBar(symbol,closedUtc) || !ClaimBrokerRequest(false)) {
      Print("REJECT BAR_OR_REQUEST_BUDGET"); ReleaseAccountLock(); QueueRejectedInstruction(signalId,side,"BAR_OR_REQUEST_BUDGET"); return;
   }
   trade.SetExpertMagicNumber(MagicNumber); trade.SetTypeFillingBySymbol(symbol); trade.SetDeviationInPoints(20);
   bool sent=side=="BUY"?trade.Buy(volume,symbol,price,sl,tp,"FTMO_ML_V2"):trade.Sell(volume,symbol,price,sl,tp,"FTMO_ML_V2");
   MqlTradeResult result; trade.Result(result);
   if(result.retcode==TRADE_RETCODE_DONE && result.order>0 && result.deal==0) {
      bool durable=QueuePendingEntry(signalId,symbol,side,result.order,volume,price,sl,tp,risk);
      Print("DEMO_FILL_AWAITING_BROKER_DEAL order=",result.order," durable=",durable," account entry lock retained");
      return;
   }
   bool filled=sent && (result.retcode==TRADE_RETCODE_DONE || result.retcode==TRADE_RETCODE_DONE_PARTIAL) && result.deal>0;
   ulong positionId=0; double commission=0;
   if(filled && HistoryDealSelect(result.deal)) {
      positionId=HistoryDealGetInteger(result.deal,DEAL_POSITION_ID);
      if(result.order==0) result.order=HistoryDealGetInteger(result.deal,DEAL_ORDER);
      commission=HistoryDealGetDouble(result.deal,DEAL_COMMISSION)+HistoryDealGetDouble(result.deal,DEAL_FEE);
   }
   if(filled && positionId==0 && PositionSelect(symbol)) positionId=PositionGetInteger(POSITION_IDENTIFIER);
   if(result.retcode==TRADE_RETCODE_PLACED || result.retcode==TRADE_RETCODE_TIMEOUT ||
      result.retcode==TRADE_RETCODE_DONE_PARTIAL || (filled && positionId==0)) {
      Print("CRITICAL_EXECUTION_UNCERTAIN retcode=",result.retcode," account entry lock retained"); return;
   }
   double actualRisk=0;
   if(filled && !OrderCalcProfit(type,symbol,result.volume,result.price,sl,actualRisk)) {
      Print("CRITICAL_FILLED_RISK_UNAVAILABLE account entry lock retained"); return;
   }
   bool protectionUnsafe=false; ulong filledTicket=0;
   if(filled) {
      for(int i=0;i<PositionsTotal();i++) {
         ulong ticket=PositionGetTicket(i);
         if(ticket>0 && (ulong)PositionGetInteger(POSITION_IDENTIFIER)==positionId) {
            filledTicket=ticket;
            double actualSl=PositionGetDouble(POSITION_SL),actualTp=PositionGetDouble(POSITION_TP);
            if(actualSl<=0 || actualTp<=0 || MathAbs(actualSl-sl)>tickSize/2 || MathAbs(actualTp-tp)>tickSize/2 ||
               MathAbs(PositionGetDouble(POSITION_VOLUME)-result.volume)>SymbolInfoDouble(symbol,SYMBOL_VOLUME_STEP)/2) protectionUnsafe=true;
            break;
         }
      }
      if(filledTicket==0) protectionUnsafe=true;
      double cappedCash=MathMin(InitialBalance,AccountInfoDouble(ACCOUNT_EQUITY))*MathMin(risk,HardRiskCapPct)/100;
      double futureFees=0;
      if(symbol=="BTCUSD" || symbol=="XAUUSD") futureFees=result.volume*MathMax(result.price,sl)*
         SymbolInfoDouble(symbol,SYMBOL_TRADE_CONTRACT_SIZE)*(symbol=="BTCUSD"?BtcCommissionRatePerSide:XauCommissionRatePerSideReserve);
      if(MathAbs(actualRisk)+MathAbs(commission)+futureFees>cappedCash) protectionUnsafe=true;
   }
   string reportError=protectionUnsafe?"POST_FILL_RISK_OR_PROTECTION_BREACH":IntegerToString((long)result.retcode);
   string body=StringFormat(
      "{\"signal_id\":\"%s\",\"position_id\":\"%I64u\",\"order_id\":\"%I64u\",\"deal_id\":\"%I64u\",\"status\":\"%s\","
      "\"side\":\"%s\",\"requested_price\":%.10f,\"fill_price\":%s,\"volume\":%.8f,\"risk_amount\":%.8f,"
      "\"sl\":%.10f,\"tp\":%.10f,\"spread\":%.8f,\"commission\":%.8f,\"error_code\":\"%s\",\"timestamp\":\"%s\"}",
      FtmoEscape(signalId),positionId,result.order,result.deal,filled?"FILLED":"FAILED",side,price,filled?DoubleToString(result.price,10):"null",
      filled?result.volume:volume,filled?MathMax(MathAbs(actualRisk),0.00000001):InitialBalance*risk/100,
      sl,tp,(tick.ask-tick.bid)/FtmoPipSize(symbol),commission,reportError,FtmoIsoUtc(TimeGMT()));
   if(!QueueReport(body)) { Print("CRITICAL_ENTRY_LOCK_RETAINED report not durable"); return; }
   if(protectionUnsafe) {
      if(filledTicket>0) { GlobalVariableSet("FTMO_UNSAFE_"+IntegerToString((long)filledTicket),1); GlobalVariablesFlush(); }
      if(filledTicket>0 && ExecutionSafetyEnabled()) {
         bool closed=SafePositionClose(filledTicket);
         Print("POST_FILL_EMERGENCY_CLOSE sent=",closed," retcode=",trade.ResultRetcode());
      }
      Print("CRITICAL_POST_FILL_RISK_PROTECTION account entry lock retained"); return;
   }
   ReleaseAccountLock(); Print(filled?"DEMO_FILLED ":"DEMO_ORDER_FAILED ",symbol," retcode=",result.retcode);
}
bool ProcessSymbol(const string symbol,const datetime candle) {
   if(!IsDemoAccount() || !TimezoneReady()) return false;
   string m15=BarsJson(symbol,PERIOD_M15,500),h1=BarsJson(symbol,PERIOD_H1,300),h4=BarsJson(symbol,PERIOD_H4,300);
   if(m15=="" || h1=="" || h4=="") { Print("WAIT_CLOSED_HISTORY ",symbol); return false; }
   if(!SendBars(symbol,"M15",m15) || !SendBars(symbol,"H1",h1) || !SendBars(symbol,"H4",h4)) { Print("BAR_INGEST_FAILED ",symbol); return false; }
   // Keep collecting history while execution switches are off. Never ask the
   // backend to reserve a trade that this terminal is unable to execute.
   if(ExecutionMode=="DEMO_AUTO" && !ExecutionSafetyEnabled()) return true;
   if(IsRuleTrialSymbol(symbol) && ExecutionMode=="DEMO_AUTO" && !RuleTrialCostsReady(symbol)) return true;
   if(IsRuleTrialSymbol(symbol) && ExecutionMode=="DEMO_AUTO" &&
      TimeGMT()>BrokerUtc(candle)+900+60) { Print("RULE_TRIAL_ENTRY_WINDOW_CLOSED ",symbol); return true; }
   if(PositionsTotal()>0 || OrdersTotal()>0 || InitialBalance<=0) return true;
   MqlTick tick; if(!FreshTick(symbol,tick)) { Print("WAIT_FRESH_QUOTE_OR_SPREAD ",symbol); return true; }
   datetime dayUtc=FtmoPraguePeriodStartUtc(TimeGMT(),false),weekUtc=FtmoPraguePeriodStartUtc(TimeGMT(),true);
   double dayPnl,dayCommission,daySwaps,weekPnl,weekCommission,weekSwaps; int tradesToday,tradesWeek;
   if(!HistoryStats(dayUtc,dayPnl,dayCommission,daySwaps,tradesToday) || !HistoryStats(weekUtc,weekPnl,weekCommission,weekSwaps,tradesWeek)) return false;
   double floating=AccountInfoDouble(ACCOUNT_EQUITY)-AccountInfoDouble(ACCOUNT_BALANCE);
   if(dayPnl+dayCommission+daySwaps+floating<=-InitialBalance*LocalDailyStopPct/100 || AccountInfoDouble(ACCOUNT_EQUITY)<=InitialBalance*(1-LocalTotalDrawdownStopPct/100)) { Print("REJECT LOCAL_EQUITY_GUARD"); return true; }
   int lossesDay,lossesGlobal; datetime lastLoss,lastEntry;
   if(!LossHistory(dayUtc,lossesDay,lossesGlobal,lastLoss,lastEntry)) return false;
   string lastLossJson=lastLoss>0?"\""+FtmoIsoUtc(lastLoss)+"\"":"null";
   string lastEntryJson=lastEntry>0?"\""+FtmoIsoUtc(lastEntry)+"\"":"null";
   datetime sessionEnd=0; bool sessionOpen=BrokerSessionOpen(symbol,sessionEnd);
   string body=StringFormat(
      "{\"account\":{\"login\":\"%I64d\",\"is_demo\":true,\"balance\":%.8f,\"equity\":%.8f,\"currency\":\"%s\","
      "\"stage\":\"%s\",\"account_type\":\"%s\",\"initial_balance\":%.8f,\"realized_pnl_today\":%.8f,\"realized_pnl_week\":%.8f,"
      "\"floating_pnl\":%.8f,\"commissions_today\":%.8f,\"swaps_today\":%.8f,\"trades_today\":%d,\"trades_week\":%d,"
      "\"consecutive_losses_day\":%d,\"consecutive_losses\":%d,\"last_loss_at\":%s,\"last_trade_at\":%s,"
      "\"positions_count\":%d,\"pending_orders_count\":%d,\"open_risk_pct\":0},"
      "\"market\":{\"symbol\":\"%s\",\"bid\":%.10f,\"ask\":%.10f,\"spread_pips\":%.8f,\"timestamp_utc\":\"%s\","
      "\"session_open\":%s,\"session_close_utc\":%s,\"session_checked_at\":\"%s\"},"
      "\"bars_m15\":%s,\"bars_h1\":%s,\"bars_h4\":%s,\"position\":null}",
      AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoDouble(ACCOUNT_BALANCE),AccountInfoDouble(ACCOUNT_EQUITY),
      FtmoEscape(AccountInfoString(ACCOUNT_CURRENCY)),FtmoEscape(AccountStage),FtmoEscape(AccountType),InitialBalance,
      dayPnl,weekPnl+weekCommission+weekSwaps,floating,dayCommission,daySwaps,tradesToday,tradesWeek,lossesDay,lossesGlobal,
      lastLossJson,lastEntryJson,PositionsTotal(),OrdersTotal(),symbol,tick.bid,tick.ask,(tick.ask-tick.bid)/FtmoPipSize(symbol),FtmoIsoUtc(BrokerUtc(tick.time)),
      sessionOpen?"true":"false",sessionEnd>0?"\""+FtmoIsoUtc(sessionEnd)+"\"":"null",FtmoIsoUtc(TimeGMT()),m15,h1,h4);
   string key=IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+"-"+symbol+"-"+IntegerToString((long)BrokerUtc(candle));
   string response; int status=PostJson("/v1/signal",body,response,"X-Idempotency-Key: "+key+"\r\n");
   if(status!=200) { Print("SIGNAL_API_FAILED ",symbol," HTTP=",status); return false; }
   Print("SIGNAL ",symbol," decision=",JsonString(response,"decision")," strategy=",JsonString(response,"strategy_version"));
   ExecuteInstruction(symbol,response,BrokerUtc(candle));
   return true;
}
void OnTradeTransaction(const MqlTradeTransaction &transaction,const MqlTradeRequest &request,const MqlTradeResult &result) {
   if(transaction.type!=TRADE_TRANSACTION_DEAL_ADD || transaction.deal==0 || !HistoryDealSelect(transaction.deal)) return;
   if((ulong)HistoryDealGetInteger(transaction.deal,DEAL_MAGIC)!=MagicNumber) return;
   ENUM_DEAL_ENTRY entry=(ENUM_DEAL_ENTRY)HistoryDealGetInteger(transaction.deal,DEAL_ENTRY);
   if(entry!=DEAL_ENTRY_OUT && entry!=DEAL_ENTRY_OUT_BY) return;
   ulong position=HistoryDealGetInteger(transaction.deal,DEAL_POSITION_ID);
   int file=FileOpen(CloseCandidatesPath(),FILE_READ|FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) { Print("CRITICAL_CLOSE_CANDIDATE_WRITE_FAILED"); return; }
   FileSeek(file,0,SEEK_END); FileWrite(file,IntegerToString((long)position)); FileFlush(file); FileClose(file);
}
bool PositionIdentifierOpen(const ulong position) {
   for(int i=0;i<PositionsTotal();i++) {
      if(PositionGetTicket(i)>0 && (ulong)PositionGetInteger(POSITION_IDENTIFIER)==position) return true;
   }
   return false;
}
bool ReconcileClosedPosition(const ulong position) {
   if(PositionIdentifierOpen(position) || !HistorySelectByPosition(position)) return false;
   double pnl=0,commission=0,exitPrice=0; ulong finalDeal=0; datetime finalTime=0; int reason=0;
   for(int i=0;i<HistoryDealsTotal();i++) {
      ulong deal=HistoryDealGetTicket(i);
      ENUM_DEAL_ENTRY entry=(ENUM_DEAL_ENTRY)HistoryDealGetInteger(deal,DEAL_ENTRY);
      if(entry!=DEAL_ENTRY_OUT && entry!=DEAL_ENTRY_OUT_BY) continue;
      pnl+=HistoryDealGetDouble(deal,DEAL_PROFIT)+HistoryDealGetDouble(deal,DEAL_SWAP);
      commission+=HistoryDealGetDouble(deal,DEAL_COMMISSION)+HistoryDealGetDouble(deal,DEAL_FEE);
      if(deal>finalDeal) {
         finalDeal=deal; finalTime=BrokerUtc((datetime)HistoryDealGetInteger(deal,DEAL_TIME));
         exitPrice=HistoryDealGetDouble(deal,DEAL_PRICE); reason=(int)HistoryDealGetInteger(deal,DEAL_REASON);
      }
   }
   if(finalDeal==0 || finalTime==0 || exitPrice<=0) return false;
   string body=StringFormat(
      "{\"signal_id\":null,\"position_id\":\"%I64u\",\"deal_id\":\"%I64u\",\"status\":\"CLOSED\",\"fill_price\":%.10f,"
      "\"commission\":%.8f,\"pnl\":%.8f,\"close_reason\":\"MT5_REASON_%d\",\"timestamp\":\"%s\"}",
      position,finalDeal,exitPrice,commission,pnl,reason,FtmoIsoUtc(finalTime));
   return QueueReport(body);
}
void ReconcileCloses() {
   string path=CloseCandidatesPath(); if(!FileIsExist(path,FILE_COMMON)) return;
   int file=FileOpen(path,FILE_READ|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return;
   ulong positions[];
   while(!FileIsEnding(file)) {
      ulong id=(ulong)StringToInteger(FileReadString(file)); if(id==0) continue;
      bool seen=false; for(int i=0;i<ArraySize(positions);i++) if(positions[i]==id) { seen=true; break; }
      if(!seen) { int size=ArraySize(positions); ArrayResize(positions,size+1); positions[size]=id; }
   }
   FileClose(file); string temporary=path+".part";
   file=FileOpen(temporary,FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return;
   for(int i=0;i<ArraySize(positions);i++) if(!ReconcileClosedPosition(positions[i])) FileWrite(file,IntegerToString((long)positions[i]));
   FileFlush(file); FileClose(file);
   if(!FileMove(temporary,FILE_COMMON,path,FILE_COMMON|FILE_REWRITE)) Print("CLOSE_CANDIDATES_REPLACE_FAILED");
}
void ManageTimeStops() {
   if(!ExecutionSafetyEnabled() || !TimezoneReady()) return;
   MqlDateTime utc; TimeToStruct(TimeGMT(),utc);
   for(int i=PositionsTotal()-1;i>=0;i--) {
      ulong ticket=PositionGetTicket(i);
      if(ticket==0 || (ulong)PositionGetInteger(POSITION_MAGIC)!=MagicNumber) continue;
      datetime opened=BrokerUtc((datetime)PositionGetInteger(POSITION_TIME)); if(opened==0) continue;
      bool maxHold=TimeGMT()-opened>=MathMin(MaxHoldMinutes,AbsoluteMaxHoldMinutes)*60;
      string positionSymbol=PositionGetString(POSITION_SYMBOL);
      bool fridayFlat=positionSymbol!="BTCUSD" && utc.day_of_week==5 && utc.hour>=18;
      datetime sessionEnd=0; bool nearClose=BrokerSessionOpen(positionSymbol,sessionEnd) && sessionEnd-TimeGMT()<=600;
      bool unprotected=PositionGetDouble(POSITION_SL)<=0 || PositionGetDouble(POSITION_TP)<=0 ||
         GlobalVariableCheck("FTMO_UNSAFE_"+IntegerToString((long)ticket));
      if(!maxHold && !fridayFlat && !nearClose && !unprotected) continue;
      trade.SetTypeFillingBySymbol(PositionGetString(POSITION_SYMBOL));
      bool sent=SafePositionClose(ticket);
      if(!sent || (trade.ResultRetcode()!=TRADE_RETCODE_DONE && trade.ResultRetcode()!=TRADE_RETCODE_DONE_PARTIAL)) Print("TIME_STOP_CLOSE_FAILED ticket=",ticket," retcode=",trade.ResultRetcode());
      else Print("TIME_STOP_CLOSED ticket=",ticket);
   }
}
void ExportNextHistory() {
   if(!HistoryExportEnabled) return;
   int slots=ArraySize(trackedSymbols)*3;
   if(exportIndex>=slots) {
      int retryAfter=exportFailures>0?60:HistoryExportIntervalSeconds;
      if(TimeGMT()-lastExportCycle<retryAfter) return;
      exportIndex=0; exportFailures=0;
   }
   int symbolIndex=exportIndex/3,frame=exportIndex%3;
   ENUM_TIMEFRAMES timeframe=frame==0?PERIOD_M15:(frame==1?PERIOD_H1:PERIOD_H4);
   string label=frame==0?"M15":(frame==1?"H1":"H4");
   bool confirmed=BrokerTimezoneConfirmed && TimezoneReady();
   if(!FtmoExportHistory(trackedSymbols[symbolIndex],timeframe,label,HistoryBarsPerTimeframe,BrokerTimeZone,confirmed,BrokerFixedUtcOffsetMinutes)) exportFailures++;
   exportIndex++; if(exportIndex==slots) lastExportCycle=TimeGMT();
}
bool NewsBrokerDayBounds(const datetime brokerTime,datetime &startUtc,datetime &endUtc,string &brokerDate) {
   if(brokerTime<=0 || !TimezoneReady()) return false;
   MqlDateTime parts; TimeToStruct(brokerTime,parts);
   if(parts.year<2007 || parts.year>2100) return false;
   parts.hour=0; parts.min=0; parts.sec=0;
   datetime wall=StructToTime(parts);
   startUtc=BrokerUtc(wall); endUtc=BrokerUtc(wall+86400);
   brokerDate=StringSubstr(FtmoIsoUtc(wall),0,10);
   return startUtc>0 && endUtc>startUtc && endUtc-startUtc>=23*3600 && endUtc-startUtc<=25*3600;
}
void ExportNewsCalendar() {
   datetime exportedAt=TimeGMT();
   if(!NewsExportEnabled || !TimezoneReady() || exportedAt-lastNewsAttempt<60 ||
      (lastNewsExport>0 && exportedAt-lastNewsExport<NewsExportIntervalSeconds)) return;
   lastNewsAttempt=exportedAt;
   MqlDateTime today; TimeToStruct(TimeTradeServer(),today); today.hour=0; today.min=0; today.sec=0;
   datetime brokerToday=StructToTime(today),fromBroker=brokerToday-86400,toBroker=brokerToday+15*86400;
   datetime fromUtc=BrokerUtc(fromBroker),toUtc=BrokerUtc(toBroker);
   if(fromUtc<=0 || toUtc<=fromUtc) { Print("NEWS_COVERAGE_TIME_UNCONFIRMED"); return; }
   MqlCalendarValue values[];
   ResetLastError();
   int count=CalendarValueHistory(values,fromBroker,toBroker-1);
   if(count<0 || GetLastError()!=0) { Print("NEWS_CALENDAR_UNAVAILABLE error=",GetLastError()); return; }
   FolderCreate("ftmo_history",FILE_COMMON);
   string temporary="ftmo_history\\news_calendar.csv.part",destination="ftmo_history\\news_calendar.csv";
   int file=FileOpen(temporary,FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_COMMON,',',CP_UTF8);
   if(file==INVALID_HANDLE) return;
   FileWrite(file,"event_time_utc","currency","impact","updated_at","event_id","name","time_mode",
      "block_start_utc","block_end_utc","source_time_mode","broker_date","broker_timezone","fixed_utc_offset_minutes");
   int rows=0,allDayRows=0;
   for(int i=0;i<count;i++) {
      MqlCalendarEvent event;
      if(!CalendarEventById(values[i].event_id,event)) { FileClose(file); Print("NEWS_EVENT_LOOKUP_FAILED"); return; }
      if(event.importance!=CALENDAR_IMPORTANCE_HIGH) continue;
      MqlCalendarCountry country;
      if(!CalendarCountryById(event.country_id,country)) { FileClose(file); Print("NEWS_COUNTRY_LOOKUP_FAILED"); return; }
      if(country.currency!="USD" && country.currency!="EUR" && country.currency!="JPY") continue;
      if(event.time_mode==CALENDAR_TIMEMODE_DATETIME) {
         datetime utc=BrokerUtc(values[i].time);
         if(utc<=0 || utc<fromUtc || utc>=toUtc) { FileClose(file); Print("NEWS_TIME_AMBIGUOUS_OR_OUTSIDE_COVERAGE"); return; }
         FileWrite(file,FtmoIsoUtc(utc),country.currency,"HIGH",FtmoIsoUtc(exportedAt),event.id,event.event_code,
            "DATETIME","","","DATETIME","",BrokerTimeZone,BrokerFixedUtcOffsetMinutes);
      } else {
         string sourceMode=event.time_mode==CALENDAR_TIMEMODE_DATE?"DATE":
            (event.time_mode==CALENDAR_TIMEMODE_NOTIME?"NOTIME":(event.time_mode==CALENDAR_TIMEMODE_TENTATIVE?"TENTATIVE":""));
         datetime startUtc,endUtc; string brokerDate;
         if(sourceMode=="" || !NewsBrokerDayBounds(values[i].time,startUtc,endUtc,brokerDate) ||
            startUtc<fromUtc || endUtc>toUtc) {
            FileClose(file); Print("NEWS_HIGH_IMPACT_DATE_UNCONFIRMED id=",event.id); return;
         }
         // A blackout interval is explicit uncertainty, never a fabricated release timestamp.
         FileWrite(file,"",country.currency,"HIGH",FtmoIsoUtc(exportedAt),event.id,event.event_code,
            "ALL_DAY",FtmoIsoUtc(startUtc),FtmoIsoUtc(endUtc),sourceMode,brokerDate,BrokerTimeZone,BrokerFixedUtcOffsetMinutes);
         allDayRows++;
      }
      rows++;
   }
   FileFlush(file); FileClose(file);
   if(rows==0) { Print("NEWS_NO_HIGH_IMPACT_EVENTS; existing calendar not refreshed"); return; }
   if(!FileMove(temporary,FILE_COMMON,destination,FILE_COMMON|FILE_REWRITE)) return;
   string metadata=StringFormat("{\"schema_version\":2,\"source\":\"MT5_ECONOMIC_CALENDAR\",\"updated_at_utc\":\"%s\",\"coverage_start_utc\":\"%s\",\"coverage_end_utc\":\"%s\",\"rows\":%d,\"all_day_rows\":%d,\"timezone_confirmed\":true,\"broker_timezone\":\"%s\"}",
      FtmoIsoUtc(exportedAt),FtmoIsoUtc(fromUtc),FtmoIsoUtc(toUtc),rows,allDayRows,BrokerTimeZone);
   temporary="ftmo_history\\news_calendar.manifest.json.part";
   file=FileOpen(temporary,FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) return;
   FileWriteString(file,metadata); FileFlush(file); FileClose(file);
   if(FileMove(temporary,FILE_COMMON,"ftmo_history\\news_calendar.manifest.json",FILE_COMMON|FILE_REWRITE)) {
      lastNewsExport=exportedAt; Print("NEWS_EXPORTED rows=",rows," all_day_rows=",allDayRows);
   }
}
int OnInit() {
   if(!BridgeSelfTests()) { Print("INIT_REJECT cryptographic/timezone self-test failed"); return INIT_FAILED; }
   if(!DemoOnly || !IsDemoAccount()) { Print("INIT_REJECT: verified MT5 demo accounts only"); return INIT_FAILED; }
   int count=FtmoParseSymbols(InputSymbols,trackedSymbols);
   if(count==0 || (ExecutionMode!="DRY_RUN" && ExecutionMode!="SHADOW" && ExecutionMode!="DEMO_AUTO")) return INIT_PARAMETERS_INCORRECT;
   if(HardRiskCapPct<=0 || HardRiskCapPct>0.20 || LocalDailyStopPct<=0 || LocalDailyStopPct>0.60 ||
      LocalTotalDrawdownStopPct<=0 || LocalTotalDrawdownStopPct>3.00 || MaxHoldMinutes<=0 ||
      AbsoluteMaxHoldMinutes>720 || AbsoluteMaxHoldMinutes<MaxHoldMinutes || SignalTtlSeconds<=0 || SignalTtlSeconds>60 ||
      MaxTickAgeSeconds<=0 || MaxTickAgeSeconds>120 || BarCloseSettleSeconds<3 ||
      MaxSpreadPipsEURUSD<=0 || MaxSpreadPipsUSDJPY<=0 || MaxSpreadPipsXAUUSD<=0 || MaxSpreadPipsBTCUSD<=0 ||
      HistoryBarsPerTimeframe<500 || HistoryExportIntervalSeconds<300 || NewsExportIntervalSeconds<300) return INIT_PARAMETERS_INCORRECT;
   if(StringLen(ApiSharedSecret)<32 || StringFind(ApiSharedSecret,"CHANGE_ME")>=0) { Print("INIT_REJECT API secret unset"); return INIT_PARAMETERS_INCORRECT; }
   if(PullbackWaiveTradeCounts && !PullbackDemoEnabled) return INIT_PARAMETERS_INCORRECT;
   if(PullbackDemoEnabled && (AllowedAccounts!="1515383827" || InitialBalance!=100000 || AccountType!="STANDARD" ||
      AccountStage!="FREE_TRIAL" || !DemoOnly || !ExecutionEnabled || ExecutionMode!="DEMO_AUTO" || HardRiskCapPct>0.01 ||
      BtcRuleTrialEnabled || XauRuleTrialEnabled || FxRuleTrialEnabled)) return INIT_PARAMETERS_INCORRECT;
   if((BtcRuleTrialEnabled || XauRuleTrialEnabled || FxRuleTrialEnabled) &&
      (InitialBalance!=50000 || AccountType!="SWING" || AccountInfoString(ACCOUNT_CURRENCY)!="USD")) return INIT_PARAMETERS_INCORRECT;
   if(FxRuleTrialEnabled && (!FxCostReserveConfirmed || FxTrialSizingReservePct<0.25 || FxTrialSizingReservePct>0.50))
      return INIT_PARAMETERS_INCORRECT;
   if(ExecutionEnabled && (ExecutionMode!="DEMO_AUTO" || !AccountAllowlisted() || InitialBalance<=0 ||
      !TimezoneReady() || StringLen(TradeHmacSecret)<32 || StringFind(TradeHmacSecret,"CHANGE_ME")>=0 ||
      (AccountStage!="FREE_TRIAL" && AccountStage!="DEMO"))) { Print("INIT_REJECT execution prerequisites missing"); return INIT_PARAMETERS_INCORRECT; }
   masterLockName="FTMO_MASTER_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN));
   GlobalVariableTemp(masterLockName);
   double masterOwner=(double)ChartID();
   if(masterOwner==0 || !GlobalVariableSetOnCondition(masterLockName,masterOwner,0)) {
      Print("INIT_REJECT another master EA already owns this account"); return INIT_FAILED;
   }
   masterLockToken=masterOwner;
   accountLockName="FTMO_ENTRY_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN));
   string initLock=accountLockName+"_INIT";
   GlobalVariableTemp(initLock);
   double owner=(double)ChartID();
   if(!GlobalVariableSetOnCondition(initLock,owner,0)) { Print("INIT_WAIT another master initializing"); return INIT_FAILED; }
   if(!GlobalVariableCheck(accountLockName)) GlobalVariableSet(accountLockName,0);
   if(!RecoverReviewedEntryLock()) {
      GlobalVariableSetOnCondition(initLock,0,owner); return INIT_FAILED;
   }
   GlobalVariablesFlush();
   GlobalVariableSetOnCondition(initLock,0,owner);
   ArrayResize(lastClosedM15,count); ArrayInitialize(lastClosedM15,0);
   ArrayResize(lastSymbolAttempt,count); ArrayInitialize(lastSymbolAttempt,0);
   trade.SetAsyncMode(false); trade.SetExpertMagicNumber(MagicNumber); EventSetTimer(5);
   if(PullbackDemoEnabled) Print("PULLBACK_DEMO_PERMISSIONS terminal=",TerminalInfoInteger(TERMINAL_TRADE_ALLOWED),
      " expert=",MQLInfoInteger(MQL_TRADE_ALLOWED)," account=",AccountInfoInteger(ACCOUNT_TRADE_ALLOWED),
      " accountExpert=",AccountInfoInteger(ACCOUNT_TRADE_EXPERT)," ready=",ExecutionSafetyEnabled());
   Print("FTMO_MULTI_2.10 initialized symbols=",InputSymbols," mode=",ExecutionMode," execution=",ExecutionEnabled);
   Print("History folder: ",TerminalInfoString(TERMINAL_COMMONDATA_PATH),"\\Files\\ftmo_history");
   return INIT_SUCCEEDED;
}
void OnDeinit(const int reason) {
   EventKillTimer();
   if(masterLockToken>0) GlobalVariableSetOnCondition(masterLockName,0,masterLockToken);
   masterLockToken=0;
}
void OnTimer() {
   if(!TerminalInfoInteger(TERMINAL_CONNECTED) || !IsDemoAccount()) return;
   if(PullbackWaiveTradeCounts) DemoDailyGate();
   ManageTimeStops();
   ReconcilePendingEntries();
   if(TimeGMT()-lastHeartbeat>=60) { SendHeartbeat(); ReconcileCloses(); FlushReports(); }
   ExportNextHistory();
   if(!TimezoneReady()) {
      if(TimeGMT()-lastDiagnostic>=60) {
         Print("UTC_UNCONFIRMED_OR_MISMATCH policy=",BrokerTimeZone," observed_offset_seconds=",(long)(TimeTradeServer()-TimeGMT()),"; raw collection only");
         lastDiagnostic=TimeGMT();
      }
      return;
   }
   ExportNewsCalendar();
   for(int i=0;i<ArraySize(trackedSymbols);i++) {
      datetime candle=iTime(trackedSymbols[i],PERIOD_M15,1),current=iTime(trackedSymbols[i],PERIOD_M15,0);
      if(candle<=0 || candle==lastClosedM15[i] || TimeCurrent()-current<BarCloseSettleSeconds) continue;
      if(TimeGMT()-lastSymbolAttempt[i]<30) continue;
      lastSymbolAttempt[i]=TimeGMT();
      if(ProcessSymbol(trackedSymbols[i],candle)) lastClosedM15[i]=candle;
   }
}
