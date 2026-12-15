# find the current day
TODAY=$(date +%Y-%m-%d)
YY=$(date -d "$TODAY " +%Y)
MM=$(date -d "$TODAY " +%m)
# run the monthly script for the current month
~/prov-month.sh $YY $MM
M0=$MM
for i in '1' '2' '3' '4' '5' '6' '7' '8' '9' '10' '11' '12' '13' '14' '15'
do
YY=$(date -d "$TODAY " +%Y)
MM=$(date -d "$TODAY " +%m)
DD=$(date -d "$TODAY " +%d)
echo "Iteration $i. Processing $YY $MM $DD"
# if the month just changed launch the monthly script on the previous month
if [ $MM != $M0 ]; then
echo "Processing previous month: $YY $MM (old: $M0)"
~/prov-month.sh $YY $MM
M0=$MM
fi
# run the daily script
~/apnic-prov-month-day.sh $YY $MM $DD
# set TODAY to previous value
TODAY=$(date -d "$TODAY -1 day" +%Y-%m-%d)
done

