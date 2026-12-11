#property strict
#property description "Record the USD calendar observed by a connected MT5 Demo terminal"
#include "FtmoCommon.mqh"

input string BrokerTimeZone="FTMO_NY_CLOSE";
input bool BrokerTimezoneConfirmed=false;
input int BrokerFixedUtcOffsetMinutes=0;

const string Directory="ftmo_history";
const string Journal="ftmo_history\\xau_us_news_observed.csv";
MqlCalendarValue lastValues[];
bool reportedHealth=false;

int OnInit() {
   if(MQLInfoInteger(MQL_TESTER) || AccountInfoInteger(ACCOUNT_TRADE_MODE)!=ACCOUNT_TRADE_MODE_DEMO)
      return INIT_FAILED;
   if(!FtmoTimezoneValid(BrokerTimeZone,BrokerTimezoneConfirmed,BrokerFixedUtcOffsetMinutes))
      return INIT_PARAMETERS_INCORRECT;
   FolderCreate(Directory,FILE_COMMON);
   return EventSetTimer(30)?INIT_SUCCEEDED:INIT_FAILED;
}

void OnDeinit(const int reason) {
   EventKillTimer();
}

int PreviousIndex(const ulong id) {
   for(int i=0;i<ArraySize(lastValues);i++)
      if(lastValues[i].id==id) return i;
   return -1;
}

bool Unchanged(const MqlCalendarValue &value,const int index) {
   if(index<0) return false;
   return lastValues[index].time==value.time && lastValues[index].period==value.period &&
      lastValues[index].revision==value.revision && lastValues[index].forecast_value==value.forecast_value &&
      lastValues[index].actual_value==value.actual_value && lastValues[index].prev_value==value.prev_value &&
      lastValues[index].revised_prev_value==value.revised_prev_value;
}

string CalendarNumber(const long value) {
   return value==LONG_MIN?"":DoubleToString((double)value/1000000.0,6);
}

void OnTimer() {
   if(!TerminalInfoInteger(TERMINAL_CONNECTED) || AccountInfoInteger(ACCOUNT_TRADE_MODE)!=ACCOUNT_TRADE_MODE_DEMO)
      return;
   datetime requested=TimeGMT(),server=TimeTradeServer();
   int offset=FtmoBrokerOffset(requested,BrokerTimeZone,BrokerFixedUtcOffsetMinutes);
   if(server<=0 || MathAbs((double)(server-requested-offset))>120) return;
   datetime from=FtmoUtcToBroker(requested-1800,BrokerTimeZone,BrokerFixedUtcOffsetMinutes);
   datetime until=FtmoUtcToBroker(requested+86400,BrokerTimeZone,BrokerFixedUtcOffsetMinutes);
   MqlCalendarValue values[];
   ResetLastError();
   int count=CalendarValueHistory(values,from,until,"US","USD");
   int calendarError=GetLastError();
   datetime received=TimeGMT();
   if(count<0 || calendarError!=0 || received<requested) {
      Print("XAU calendar capture failed. Error ",calendarError);
      return;
   }
   if(count==0) {
      if(!reportedHealth) Print("XAU_NEWS_RECORDER_ACTIVE published_window=0");
      reportedHealth=true;
      return;
   }

   int handle=FileOpen(Journal,FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ|FILE_COMMON,',',CP_UTF8);
   if(handle==INVALID_HANDLE) {
      Print("XAU calendar journal open failed. Error ",GetLastError());
      return;
   }
   bool success=true;
   if(FileSize(handle)==0) {
      success=FileWrite(handle,"scheduled_utc","received_utc","event_code","event_id","value_id","period",
         "revision","forecast","actual","previous","revised_previous")>0;
   }
   success=success && FileSeek(handle,0,SEEK_END);
   for(int i=0;i<count && success;i++) {
      int old=PreviousIndex(values[i].id);
      if(Unchanged(values[i],old)) continue;
      MqlCalendarEvent event;
      if(!CalendarEventById(values[i].event_id,event)) continue;
      if(event.importance!=CALENDAR_IMPORTANCE_HIGH || event.time_mode!=CALENDAR_TIMEMODE_DATETIME) continue;
      datetime scheduled=FtmoBrokerToUtc(values[i].time,BrokerTimeZone,BrokerTimezoneConfirmed,BrokerFixedUtcOffsetMinutes);
      if(scheduled<=0) continue;
      success=FileWrite(handle,FtmoIsoUtc(scheduled),FtmoIsoUtc(received),event.event_code,values[i].event_id,
         values[i].id,TimeToString(values[i].period,TIME_DATE|TIME_MINUTES),values[i].revision,
         CalendarNumber(values[i].forecast_value),CalendarNumber(values[i].actual_value),
         CalendarNumber(values[i].prev_value),CalendarNumber(values[i].revised_prev_value))>0;
      if(!success) break;
      if(old<0) {
         old=ArraySize(lastValues);
         if(ArrayResize(lastValues,old+1)!=old+1) break;
      }
      lastValues[old]=values[i];
   }
   FileFlush(handle);
   FileClose(handle);
   if(!success) Print("XAU calendar journal write failed. Error ",GetLastError());
   else if(!reportedHealth) {
      Print("XAU_NEWS_RECORDER_ACTIVE downloaded=",count);
      reportedHealth=true;
   }

   int kept=0;
   for(int i=0;i<ArraySize(lastValues);i++)
      if(lastValues[i].time>=from) lastValues[kept++]=lastValues[i];
   ArrayResize(lastValues,kept);
}
