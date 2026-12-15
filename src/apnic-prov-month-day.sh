# Get the date
YY=$1
MM=$2
DD=$3
# then run a loop to compute the daily summaries.
STORE=/storage/ITHI/APNIC
SRC="$STORE/$YY/$MM"
RES="$STORE/results/$YY/$MM"
mkdir -p $RES
TEMP="$RES/tmp/"
mkdir -p $TEMP
# go to the ithi/resolver script location
previous=`pwd`
cd ~/ithitools/resolver
# get the list of inputs for that day
DAYDIR="$SRC/$DD"
if [ -d $DAYDIR ]; then
# run the daily script
LIST=`ls $DAYDIR/*.bz2`
TAG="$YY-$MM-$DD"
python ./rsv_pdns_file.py $RES $TEMP $TAG $LIST
else
echo "No data yet in $DAYDIR"
fi
# go back to the previous location
cd $previous
echo "done with $YY $MM $DD"

