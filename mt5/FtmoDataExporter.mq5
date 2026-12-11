#property strict
#property script_show_inputs
#property version "2.10"
#include "FtmoCommon.mqh"
input string InputSymbols="XAUUSD,USDJPY,EURUSD";
input int BarsPerTimeframe=100000;
input string BrokerTimeZone="UNCONFIRMED";
input bool BrokerTimezoneConfirmed=false;
input int BrokerFixedUtcOffsetMinutes=0;
void OnStart() {
   string symbols[]; int count=FtmoParseSymbols(InputSymbols,symbols);
   if(count==0 || BarsPerTimeframe<500) { Print("Invalid symbols/history size"); return; }
   Print("History folder: ",TerminalInfoString(TERMINAL_COMMONDATA_PATH),"\\Files\\ftmo_history");
   if(!BrokerTimezoneConfirmed) Print("RAW_EXPORT_ONLY: timezone unconfirmed; training must remain blocked.");
   for(int i=0;i<count;i++) {
      FtmoExportHistory(symbols[i],PERIOD_M15,"M15",BarsPerTimeframe,BrokerTimeZone,BrokerTimezoneConfirmed,BrokerFixedUtcOffsetMinutes);
      FtmoExportHistory(symbols[i],PERIOD_H1,"H1",BarsPerTimeframe,BrokerTimeZone,BrokerTimezoneConfirmed,BrokerFixedUtcOffsetMinutes);
      FtmoExportHistory(symbols[i],PERIOD_H4,"H4",BarsPerTimeframe,BrokerTimeZone,BrokerTimezoneConfirmed,BrokerFixedUtcOffsetMinutes);
   }
}
