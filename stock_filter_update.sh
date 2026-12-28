#!/bin/sh

/home/bam/my_random_sleep 1153

cd /home/bam/stock_filter
echo "`date`" > last_update_of_stock_filter.txt
sync

make data
sync

make model
sync

git status

git add -u

git status

git commit -S -m "`date`"
git push origin main
