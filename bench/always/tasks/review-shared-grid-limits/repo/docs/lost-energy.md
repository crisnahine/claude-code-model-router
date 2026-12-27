# The report of lost energy

`report <month>` prints one line for each connection: its id and the energy in kilowatt-hours that was lost there in the month because of orders, rounded to
whole ones. The operator pays for it by this list.

- **REP-1.** The energy lost at a connection is that of all its parks together.
- **REP-2.** `data/available/<month>.csv` has what each park could have delivered in each quarter hour, in kilowatts, worked out from the sun sensors. If that is more than the
  park's set point, the difference was lost for a quarter of an hour. If it isn't, nothing was lost.
- **REP-3.** The set point of a quarter hour is the last one in the journal at or before its beginning, as long as the controller still kept it then (SND-2). Without one, or after
  a release, nothing was lost.
- **REP-4.** Quarter hours and months are in UTC.
