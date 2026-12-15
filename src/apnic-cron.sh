STORE=/storage/ITHI/APNIC
TODAY=$(date +%Y-%m-%d)
RUNDAY=%d
for i in '1' '2' '3' '4' '5' '6' '7' '8' '9' '10' '11' '12' '13' '14' '15'
do
YY=$(date -d "$TODAY " +%Y)
MM=$(date -d "$TODAY " +%m)
DD=$(date -d "$TODAY " +%d)
TESTFILE="$STORE/$YY/$MM/$DD/queries-am-$YY-$MM-$DD.log.bz2"
echo "~/apnic-daily.sh $YY $MM $DD"
~/apnic-daily.sh $YY $MM $DD
#~/apnic-daily2.sh $YY $MM $DD
TODAY=$(date -d "$TODAY -1 day" +%Y-%m-%d)
done
REPORT="apnic-prov-report-%RUNDAY.txt"
~/apnic-prov-cron.sh > $REPORT

