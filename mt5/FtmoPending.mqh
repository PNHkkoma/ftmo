#ifndef FTMO_PENDING_MQH
#define FTMO_PENDING_MQH

string PendingEntriesPath() { return "ftmo_pending_entries_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+".jsonl"; }

bool QueuePendingEntry(const string signal,const string symbol,const string side,const ulong order,
                       const double volume,const double price,const double sl,const double tp,const double risk) {
   string line=StringFormat("{\"signal_id\":\"%s\",\"symbol\":\"%s\",\"side\":\"%s\",\"order_id\":\"%I64u\","
      "\"volume\":%.8f,\"requested_price\":%.10f,\"sl\":%.10f,\"tp\":%.10f,\"risk_pct\":%.8f}",
      signal,symbol,side,order,volume,price,sl,tp,risk);
   int file=FileOpen(PendingEntriesPath(),FILE_READ|FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) return false;
   FileSeek(file,0,SEEK_END); uint n=FileWrite(file,line); FileFlush(file); FileClose(file); return n>0;
}

bool ResolvePendingEntry(const string line) {
   string symbol=JsonString(line,"symbol"),side=JsonString(line,"side"),signal=JsonString(line,"signal_id");
   ulong order=(ulong)StringToInteger(JsonString(line,"order_id"));
   double expectedVolume=JsonNumber(line,"volume"),sl=JsonNumber(line,"sl"),tp=JsonNumber(line,"tp");
   double requested=JsonNumber(line,"requested_price"),risk=JsonNumber(line,"risk_pct");
   if(order==0 || signal=="" || (side!="BUY" && side!="SELL") || expectedVolume<=0 || sl<=0 || tp<=0 || risk<=0 || risk>HardRiskCapPct) return false;
   if((BtcRuleTrialEnabled || XauRuleTrialEnabled) &&
      !((symbol=="BTCUSD" && BtcRuleTrialEnabled && risk<=0.02) ||
        (symbol=="XAUUSD" && XauRuleTrialEnabled && risk<=0.02))) return false;
   if(!HistorySelect(TimeTradeServer()-7*86400,TimeTradeServer()+60) || !HistoryOrderSelect(order)) return false;
   if(HistoryOrderGetInteger(order,ORDER_STATE)!=ORDER_STATE_FILLED ||
      (ulong)HistoryOrderGetInteger(order,ORDER_MAGIC)!=MagicNumber || HistoryOrderGetString(order,ORDER_SYMBOL)!=symbol) return false;
   // HistoryOrderSelect does not replace the deal list. Match by broker order ID,
   // never by symbol/comment alone. Multiple fills must sum to the expected size.
   double volume=0,weightedPrice=0,commission=0; ulong lastDeal=0,position=0; datetime fillTime=0;
   for(int i=0;i<HistoryDealsTotal();i++) {
      ulong deal=HistoryDealGetTicket(i);
      if((ulong)HistoryDealGetInteger(deal,DEAL_ORDER)!=order) continue;
      if(HistoryDealGetInteger(deal,DEAL_ENTRY)!=DEAL_ENTRY_IN ||
         (ulong)HistoryDealGetInteger(deal,DEAL_MAGIC)!=MagicNumber || HistoryDealGetString(deal,DEAL_SYMBOL)!=symbol ||
         HistoryDealGetInteger(deal,DEAL_TYPE)!=(side=="BUY"?DEAL_TYPE_BUY:DEAL_TYPE_SELL)) return false;
      ulong id=(ulong)HistoryDealGetInteger(deal,DEAL_POSITION_ID);
      if(id==0 || (position>0 && position!=id)) return false;
      position=id; double v=HistoryDealGetDouble(deal,DEAL_VOLUME);
      volume+=v; weightedPrice+=v*HistoryDealGetDouble(deal,DEAL_PRICE);
      commission+=HistoryDealGetDouble(deal,DEAL_COMMISSION)+HistoryDealGetDouble(deal,DEAL_FEE);
      if(deal>lastDeal) { lastDeal=deal; fillTime=BrokerUtc((datetime)HistoryDealGetInteger(deal,DEAL_TIME)); }
   }
   double step=SymbolInfoDouble(symbol,SYMBOL_VOLUME_STEP),tick=SymbolInfoDouble(symbol,SYMBOL_TRADE_TICK_SIZE);
   if(lastDeal==0 || fillTime<=0 || volume<=0 || step<=0 || tick<=0 || MathAbs(volume-expectedVolume)>step/2) return false;
   double price=weightedPrice/volume,loss=0;
   if(!OrderCalcProfit(side=="BUY"?ORDER_TYPE_BUY:ORDER_TYPE_SELL,symbol,volume,price,sl,loss) || loss>=0) return false;
   bool unsafe=MathAbs(HistoryOrderGetDouble(order,ORDER_SL)-sl)>tick/2 ||
      MathAbs(HistoryOrderGetDouble(order,ORDER_TP)-tp)>tick/2;
   ulong ticket=0;
   for(int i=0;i<PositionsTotal();i++) {
      ulong t=PositionGetTicket(i);
      if(t>0 && (ulong)PositionGetInteger(POSITION_IDENTIFIER)==position) {
         ticket=t;
         if(MathAbs(PositionGetDouble(POSITION_SL)-sl)>tick/2 || MathAbs(PositionGetDouble(POSITION_TP)-tp)>tick/2 ||
            MathAbs(PositionGetDouble(POSITION_VOLUME)-volume)>step/2) unsafe=true;
         break;
      }
   }
   double cash=MathMin(InitialBalance,AccountInfoDouble(ACCOUNT_EQUITY))*risk/100;
   if(IsRuleTrialSymbol(symbol)) cash=MathMin(cash,10);
   double futureFees=0;
   if(symbol=="BTCUSD" || symbol=="XAUUSD") futureFees=volume*MathMax(price,sl)*
      SymbolInfoDouble(symbol,SYMBOL_TRADE_CONTRACT_SIZE)*(symbol=="BTCUSD"?BtcCommissionRatePerSide:XauCommissionRatePerSideReserve);
   if(-loss+MathMax(0,-commission)+futureFees>cash) unsafe=true;
   if(unsafe && ticket>0) {
      GlobalVariableSet("FTMO_UNSAFE_"+IntegerToString((long)ticket),1); GlobalVariablesFlush();
      if(ExecutionSafetyEnabled()) SafePositionClose(ticket);
   }
   string body=StringFormat("{\"signal_id\":\"%s\",\"position_id\":\"%I64u\",\"order_id\":\"%I64u\",\"deal_id\":\"%I64u\","
      "\"status\":\"FILLED\",\"side\":\"%s\",\"requested_price\":%s,\"fill_price\":%.10f,\"volume\":%.8f,"
      "\"risk_amount\":%.8f,\"sl\":%.10f,\"tp\":%.10f,\"commission\":%.8f,\"error_code\":\"%s\",\"timestamp\":\"%s\"}",
      signal,position,order,lastDeal,side,requested>0?DoubleToString(requested,10):"null",price,volume,-loss,sl,tp,commission,
      unsafe?"POST_FILL_RISK_OR_PROTECTION_BREACH":"RECONCILED_BROKER_DEAL",FtmoIsoUtc(fillTime));
   if(!QueueReport(body)) return false;
   int file=FileOpen(CloseCandidatesPath(),FILE_READ|FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) return false;
   FileSeek(file,0,SEEK_END); uint n=FileWrite(file,IntegerToString((long)position)); FileFlush(file); FileClose(file);
   if(n==0) return false;
   if(!unsafe) {
      // This account has one exclusive EA and one pending execution. Release only
      // after durable broker-correlated evidence; backend lease still guards it.
      GlobalVariableSet(accountLockName,0); GlobalVariablesFlush(); accountLockToken=0;
   }
   Print("DEMO_FILL_RECONCILED ",symbol," order=",order," deal=",lastDeal," risk_cash=",DoubleToString(-loss,2));
   return true;
}

void ReconcilePendingEntries() {
   string path=PendingEntriesPath(); if(!FileIsExist(path,FILE_COMMON)) return;
   int file=FileOpen(path,FILE_READ|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return;
   string keep[];
   while(!FileIsEnding(file)) {
      string line=FileReadString(file); if(line=="") continue;
      if(!ResolvePendingEntry(line)) { int n=ArraySize(keep); ArrayResize(keep,n+1); keep[n]=line; }
   }
   FileClose(file);
   file=FileOpen(path+".part",FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return;
   for(int i=0;i<ArraySize(keep);i++) if(FileWrite(file,keep[i])==0) { FileClose(file); return; }
   FileFlush(file); FileClose(file); FileMove(path+".part",FILE_COMMON,path,FILE_COMMON|FILE_REWRITE);
}

void ExportDemoDealAudit() {
   if(!IsDemoAccount() || !TimezoneReady() || !HistorySelect(TimeTradeServer()-7*86400,TimeTradeServer()+60)) return;
   string json="{\"timestamp_utc\":\""+FtmoIsoUtc(TimeGMT())+"\",\"deals\":["; int count=0;
   for(int i=0;i<HistoryDealsTotal();i++) {
      ulong deal=HistoryDealGetTicket(i); long type=HistoryDealGetInteger(deal,DEAL_TYPE);
      if(type!=DEAL_TYPE_BUY && type!=DEAL_TYPE_SELL) continue;
      if(count++>0) json+=",";
      json+=StringFormat("{\"deal\":\"%I64u\",\"order\":\"%I64u\",\"position\":\"%I64u\",\"magic\":%I64d,"
         "\"symbol\":\"%s\",\"entry_type\":%I64d,\"price\":%.10f,\"volume\":%.8f,\"profit\":%.8f,"
         "\"commission\":%.8f,\"fee\":%.8f,\"swap\":%.8f,\"reason\":%I64d,\"time\":\"%s\"}",
         deal,HistoryDealGetInteger(deal,DEAL_ORDER),HistoryDealGetInteger(deal,DEAL_POSITION_ID),HistoryDealGetInteger(deal,DEAL_MAGIC),
         HistoryDealGetString(deal,DEAL_SYMBOL),HistoryDealGetInteger(deal,DEAL_ENTRY),HistoryDealGetDouble(deal,DEAL_PRICE),
         HistoryDealGetDouble(deal,DEAL_VOLUME),HistoryDealGetDouble(deal,DEAL_PROFIT),HistoryDealGetDouble(deal,DEAL_COMMISSION),
         HistoryDealGetDouble(deal,DEAL_FEE),HistoryDealGetDouble(deal,DEAL_SWAP),HistoryDealGetInteger(deal,DEAL_REASON),
         FtmoIsoUtc(BrokerUtc((datetime)HistoryDealGetInteger(deal,DEAL_TIME))));
   }
   json+="]}"; string path="ftmo_history\\demo-deals.json",temp=path+".part";
   int file=FileOpen(temp,FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON); if(file==INVALID_HANDLE) return;
   FileWriteString(file,json); FileFlush(file); FileClose(file); FileMove(temp,FILE_COMMON,path,FILE_COMMON|FILE_REWRITE);
}
#endif
