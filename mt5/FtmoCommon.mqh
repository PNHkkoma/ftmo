#ifndef FTMO_COMMON_MQH
#define FTMO_COMMON_MQH

string FtmoIsoUtc(const datetime value) {
   MqlDateTime dt; TimeToStruct(value,dt);
   return StringFormat("%04d-%02d-%02dT%02d:%02d:%02dZ",dt.year,dt.mon,dt.day,dt.hour,dt.min,dt.sec);
}
string FtmoEscape(const string value) {
   string result=value;
   StringReplace(result,"\\","\\\\"); StringReplace(result,"\"","\\\"");
   StringReplace(result,"\r","\\r"); StringReplace(result,"\n","\\n");
   return result;
}
double FtmoPipSize(const string symbol) {
   if(symbol=="EURUSD") return 0.0001;
   if(symbol=="USDJPY") return 0.01;
   if(symbol=="XAUUSD") return 0.1; // Explicit unit, not a tick-size assumption.
   if(symbol=="BTCUSD") return 1.0; // Research unit = one USD, not tick size.
   return 0;
}
int FtmoParseSymbols(const string value,string &symbols[]) {
   string compact=value; StringReplace(compact," ",""); StringToUpper(compact);
   int count=StringSplit(compact,',',symbols);
   if(count<1 || count>4) return 0;
   for(int i=0;i<count;i++) {
      if(FtmoPipSize(symbols[i])<=0 || !SymbolSelect(symbols[i],true)) return 0;
      for(int j=0;j<i;j++) if(symbols[i]==symbols[j]) return 0;
   }
   return count;
}
datetime FtmoSunday(const int year,const int month,const int ordinal,const int hour) {
   MqlDateTime dt={}; dt.year=year; dt.mon=month; dt.day=1; dt.hour=hour;
   datetime first=StructToTime(dt); TimeToStruct(first,dt);
   int firstSunday=1+(7-dt.day_of_week)%7;
   if(ordinal>0) dt.day=firstSunday+(ordinal-1)*7;
   else {
      dt.mon=month+1; if(dt.mon==13) { dt.mon=1; dt.year++; }
      dt.day=1; datetime last=StructToTime(dt)-86400; TimeToStruct(last,dt);
      dt.day-=dt.day_of_week;
   }
   dt.hour=hour; dt.min=0; dt.sec=0;
   return StructToTime(dt);
}
bool FtmoEuDstUtc(const datetime utc) {
   MqlDateTime dt; TimeToStruct(utc,dt);
   return utc>=FtmoSunday(dt.year,3,-1,1) && utc<FtmoSunday(dt.year,10,-1,1);
}
bool FtmoUsDstUtc(const datetime utc) {
   MqlDateTime dt; TimeToStruct(utc,dt);
   if(dt.year<2007) return false;
   return utc>=FtmoSunday(dt.year,3,2,7) && utc<FtmoSunday(dt.year,11,1,6);
}
bool FtmoTimezoneValid(const string policy,const bool confirmed,const int fixedMinutes) {
   if(!confirmed) return false;
   if(policy=="UTC" || policy=="EU_EET_EEST" || policy=="FTMO_NY_CLOSE") return true;
   return policy=="FIXED" && fixedMinutes>=-720 && fixedMinutes<=840 && fixedMinutes%15==0;
}
int FtmoBrokerOffset(const datetime utc,const string policy,const int fixedMinutes) {
   if(policy=="UTC") return 0;
   if(policy=="FIXED") return fixedMinutes*60;
   if(policy=="EU_EET_EEST") return FtmoEuDstUtc(utc)?10800:7200;
   if(policy=="FTMO_NY_CLOSE") return FtmoUsDstUtc(utc)?10800:7200;
   return 999999;
}
datetime FtmoBrokerToUtc(const datetime broker,const string policy,const bool confirmed,const int fixedMinutes) {
   if(!FtmoTimezoneValid(policy,confirmed,fixedMinutes)) return 0;
   if(policy=="UTC") return broker;
   if(policy=="FIXED") return broker-fixedMinutes*60;
   datetime standard=broker-7200,daylight=broker-10800;
   bool validStandard=FtmoBrokerOffset(standard,policy,fixedMinutes)==7200;
   bool validDaylight=FtmoBrokerOffset(daylight,policy,fixedMinutes)==10800;
   if(validStandard==validDaylight) return 0; // DST folds/gaps must never be guessed.
   return validStandard?standard:daylight;
}
datetime FtmoUtcToBroker(const datetime utc,const string policy,const int fixedMinutes) {
   return utc+FtmoBrokerOffset(utc,policy,fixedMinutes);
}
datetime FtmoPraguePeriodStartUtc(const datetime nowUtc,const bool week) {
   int offset=FtmoEuDstUtc(nowUtc)?7200:3600;
   MqlDateTime dt; TimeToStruct(nowUtc+offset,dt);
   dt.hour=0; dt.min=0; dt.sec=0;
   datetime wall=StructToTime(dt);
   if(week) wall-=(dt.day_of_week==0?6:dt.day_of_week-1)*86400;
   datetime standard=wall-3600;
   return FtmoEuDstUtc(standard)?wall-7200:standard;
}
bool FtmoExportHistory(const string symbol,const ENUM_TIMEFRAMES timeframe,const string label,
                       const int maxBars,const string policy,const bool confirmed,const int fixedMinutes) {
   MqlRates rates[];
   int terminalLimit=(int)TerminalInfoInteger(TERMINAL_MAXBARS);
   int requested=terminalLimit>1?(int)MathMin(maxBars,terminalLimit-1):maxBars;
   ResetLastError();
   int copied=CopyRates(symbol,timeframe,1,requested,rates);
   int historyError=GetLastError();
   if(copied<200 || !SeriesInfoInteger(symbol,timeframe,SERIES_SYNCHRONIZED)) {
      Print("HISTORY_WAIT ",symbol," ",label," bars=",copied," requested=",requested," error=",historyError); return false;
   }
   FolderCreate("ftmo_history",FILE_COMMON);
   string stem="ftmo_history\\"+symbol+"_"+label;
   string temporary=stem+".csv.part",destination=stem+".csv";
   int file=FileOpen(temporary,FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_COMMON,',');
   if(file==INVALID_HANDLE) { Print("HISTORY_FILE_ERROR ",GetLastError()); return false; }
   FileWrite(file,"broker_time","open","high","low","close","tick_volume","spread_points","point","pip_size");
   int digits=(int)SymbolInfoInteger(symbol,SYMBOL_DIGITS);
   double point=SymbolInfoDouble(symbol,SYMBOL_POINT);
   datetime previous=0;
   for(int i=0;i<copied;i++) {
      if(rates[i].time<=previous || rates[i].open<=0 || rates[i].close<=0 || rates[i].low<=0 ||
         rates[i].high<MathMax(rates[i].open,rates[i].close) || rates[i].low>MathMin(rates[i].open,rates[i].close)) {
         FileClose(file); Print("HISTORY_INVALID_BAR ",symbol," ",label); return false;
      }
      previous=rates[i].time;
      FileWrite(file,TimeToString(rates[i].time,TIME_DATE|TIME_SECONDS),
         DoubleToString(rates[i].open,digits),DoubleToString(rates[i].high,digits),
         DoubleToString(rates[i].low,digits),DoubleToString(rates[i].close,digits),
         rates[i].tick_volume,rates[i].spread,DoubleToString(point,10),DoubleToString(FtmoPipSize(symbol),10));
   }
   FileFlush(file); FileClose(file);
   if(!FileMove(temporary,FILE_COMMON,destination,FILE_COMMON|FILE_REWRITE)) return false;
   string metadata=StringFormat(
      "{\"symbol\":\"%s\",\"timeframe\":\"%s\",\"timestamp_semantics\":\"broker_wall_time\","
      "\"broker_timezone\":\"%s\",\"timezone_confirmed\":%s,\"fixed_utc_offset_minutes\":%d,"
      "\"exported_at_utc\":\"%s\",\"last_closed_broker_time\":\"%s\",\"rows\":%d,"
      "\"point\":%.10f,\"pip_size\":%.10f,\"closed_bars_only\":true}",
      symbol,label,FtmoEscape(policy),confirmed?"true":"false",fixedMinutes,FtmoIsoUtc(TimeGMT()),
      TimeToString(rates[copied-1].time,TIME_DATE|TIME_SECONDS),copied,point,FtmoPipSize(symbol));
   temporary=stem+".manifest.json.part"; destination=stem+".manifest.json";
   file=FileOpen(temporary,FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(file==INVALID_HANDLE) return false;
   FileWriteString(file,metadata); FileFlush(file); FileClose(file);
   if(!FileMove(temporary,FILE_COMMON,destination,FILE_COMMON|FILE_REWRITE)) return false;
   Print("HISTORY_EXPORTED ",symbol," ",label," rows=",copied," timezone_confirmed=",confirmed);
   return true;
}
#endif
