#!/bin/bash
# usage: dl.sh ID OUTFILE
set -e
curl -sSL --retry 3 --max-time 900 "https://drive.usercontent.google.com/download?id=$1&export=download&confirm=t" -o "$2"
