#!/bin/sh

cd /home/bam/stock_filter

sync

make data

sync

make model

sync

git status

git add -u

git status

git commit -S -m "`date`"

git status

git push origin main

git status

git log
