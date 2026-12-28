#!/bin/sh

# comment out if not present
/home/bam/my_random_sleep 1153

cd /home/bam/stock_filter
echo "`date`" > last_update_of_stock_filter.txt
sync

make data
sync

make model
sync

# Update the date in README.md to today's YYYY-MM-DD (or include time: $(date -u +'%Y-%m-%d %H:%M UTC'))
TODAY=$(date -u +'%Y-%m-%d')
sed -i -E "s/(All specified series, FRED included, are cached and in use as of )[0-9]{4}-[0-9]{2}-[0-9]{2}(\.)/\1${TODAY}\2/" README.md

git status

git add -u

git status

git commit -S -m "`date`"
git push origin main
