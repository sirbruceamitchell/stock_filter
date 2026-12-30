#!/bin/sh

/home/bam/my_random_sleep 1153

cd /home/bam/stock_filter
git pull --recurse-submodules 
echo "`date`" > last_update_of_stock_filter.txt
sync

make data
sync

make model
sync

# 3. Update the "as of" date in README.md to today's UTC date
TODAY=$(date -u +'%Y-%m-%d')
sed -i -E "s/(All specified series, FRED included, are cached and in use as of )[0-9]{4}-[0-9]{2}-[0-9]{2}(\.)/\1${TODAY}\2/" README.md

# 4. Update a tiny .py version stamp so Streamlit Cloud immediately pulls the commit
echo "DATA_UPDATED_AT = \"$(date -u +'%Y-%m-%dT%H:%M:%SZ')\"" > src/_data_stamp.py

# 5. Commit and push everything to main
git add data/processed/ README.md src/_data_stamp.py
git add -u
git commit -S -m "Update data as of ${TODAY}"
git push origin main
