#!/bin/bash
set -euo pipefail

/home/bam/my_random_sleep 1153

cd /home/bam/stock_filter
git pull --recurse-submodules 
echo "`date`" > last_update_of_stock_filter.txt
sync

make data
sync

make model
sync

# 3. Capture full local timestamp with timezone offset and abbreviation
STAMP=$(date +"%a %b %Y-%m-%d %H:%M:%S %z %Z")

# 4. Update README.md "as of" line (matches either old YYYY-MM-DD or new full format)
sed -i -E "s/(All specified series, FRED included, are cached and in use as of )[^.]+(\.)/\1${STAMP}\2/" README.md

# 5. Update a tiny .py version stamp so Streamlit Cloud immediately pulls the commit
# 5. Update the Python trigger file so Streamlit Cloud pulls immediately
echo "DATA_UPDATED_AT = \"${STAMP}\"" > src/_data_stamp.py


# 6. Commit and push everything to main
git add data/processed/ README.md src/_data_stamp.py
git add -u
git commit -S -m "Update data as of ${STAMP}"
git push origin main
