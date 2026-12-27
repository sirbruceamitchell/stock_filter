#!/bin/sh

cd /home/bam/stock_filter
sync

make data
sync

make model
sync

git add -u
git commit -S -m "`date`"
git push origin main
