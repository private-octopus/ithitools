# Download the APNIC logs of one day. wget reads the potaroo credentials from ~/.netrc
Y=$1
M=$2
D=$3

if [ ! -f ~/.netrc ]; then
    echo "Missing ~/.netrc with the www.potaroo.net credentials"
fi

DY="/storage/ITHI/APNIC/$Y"
mkdir -p $DY
DM="$DY/$M"
mkdir -p $DM
DD="$DM/$D"
mkdir -p $DD

cd $DD
U="https://www.potaroo.net/octo/octodata/$Y/$M/$D"

for srv in 'am' 'ap' 'eu' 'hk' 'in' 'la'
do
    E="e"
    SE="$srv$E"
    F="queries-$srv-$Y-$M-$D.log.bz2"
    G="queries-$SE-$Y-$M-$D.log.bz2"
    H="queries-$SE-2-$Y-$M-$D.log.bz2"
    L="$srv-httpd-access.log.bz2"
    for X in "$F" "$G" "$H" "$L"
    do
        UF="$U/$X"
        if [ ! -f $X ]; then
            echo "Missing: $X"
            wget -q $UF
        fi
    done
done

