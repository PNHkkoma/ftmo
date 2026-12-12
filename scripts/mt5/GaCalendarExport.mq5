#property strict
// Xuat lich kinh te MT5 (gio server) ra CSV. Chi doc, khong dat lenh.
string Clean(string v) { StringReplace(v,"\t"," "); StringReplace(v,"\r"," "); StringReplace(v,"\n"," "); return v; }
string Num(const long v) { return v==LONG_MIN?"":DoubleToString((double)v/1000000.0,4); }
void OnStart() {
   for(int i=0;i<60 && !TerminalInfoInteger(TERMINAL_CONNECTED);i++) Sleep(1000);
   Sleep(5000);
   int h=FileOpen("ga_calendar.tsv",FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON,0,CP_UTF8);
   if(h==INVALID_HANDLE) { Print("GA open failed ",GetLastError()); return; }
   FileWriteString(h,"server_time\tcountry\tevent_id\tcode\tname\timportance\ttime_mode\tunit\tmultiplier\tdigits\tactual\tforecast\tprevious\trevised\tperiod\n");
   string cc[]={"US","EU","CN","GB","JP"};
   int total=0;
   for(int c=0;c<ArraySize(cc);c++) {
      for(int y=2007;y<=2027;y++) for(int half=0;half<2;half++) {
         datetime a=StringToTime(StringFormat("%d.%s.01 00:00",y,half==0?"01":"07"));
         datetime b=half==0?StringToTime(StringFormat("%d.07.01 00:00",y))-1:StringToTime(StringFormat("%d.01.01 00:00",y+1))-1;
         MqlCalendarValue v[]; ResetLastError();
         int n=-1;
         for(int t=0;t<5;t++) { n=CalendarValueHistory(v,a,b,cc[c]); if(n>0 || (n==0 && GetLastError()==0)) break; Sleep(2000); }
         for(int i=0;i<ArraySize(v);i++) {
            MqlCalendarEvent e; if(!CalendarEventById(v[i].event_id,e)) continue;
            if(e.importance<CALENDAR_IMPORTANCE_MODERATE) continue;
            if(cc[c]!="US" && e.importance!=CALENDAR_IMPORTANCE_HIGH) continue;
            FileWriteString(h,StringFormat("%s\t%s\t%I64u\t%s\t%s\t%d\t%d\t%d\t%d\t%d\t%s\t%s\t%s\t%s\t%s\n",
               TimeToString(v[i].time,TIME_DATE|TIME_MINUTES),cc[c],v[i].event_id,e.event_code,Clean(e.name),(int)e.importance,(int)e.time_mode,
               (int)e.unit,(int)e.multiplier,(int)e.digits,Num(v[i].actual_value),Num(v[i].forecast_value),Num(v[i].prev_value),Num(v[i].revised_prev_value),
               TimeToString(v[i].period,TIME_DATE)));
            total++;
         }
      }
   }
   FileClose(h);
   int d=FileOpen("ga_calendar.done",FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   FileWriteString(d,IntegerToString(total)+" server="+TimeToString(TimeTradeServer())+" gmt="+TimeToString(TimeGMT()));
   FileClose(d);
   Print("GA calendar rows ",total);
}