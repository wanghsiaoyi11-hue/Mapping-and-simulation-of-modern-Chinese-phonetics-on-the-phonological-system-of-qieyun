#!/usr/bin/env bash
cd /e/deepseekharnessworkspace/middle_chinese || exit 1
dl() { # url outfile
  for i in 1 2 3 4 5; do
    curl -sSL -C - --max-time 300 --retry 2 --retry-delay 3 "$1" -o "$2" && break
    sleep 3
  done
  echo "$(date +%H:%M:%S) $2 -> $(stat -c%s "$2" 2>/dev/null) bytes"
}
dl 'https://raw.githubusercontent.com/nk2028/tshet-uinh-data/main/%E9%9F%BB%E6%9B%B8/%E5%BB%A3%E9%9F%BB.csv' data/guangyun.csv
dl 'https://raw.githubusercontent.com/nk2028/tshet-uinh-examples/main/wangli.js' ref/wangli.js
dl 'https://raw.githubusercontent.com/nk2028/tshet-uinh-examples/main/baxter.js' ref/baxter.js
dl 'https://raw.githubusercontent.com/nk2028/tshet-uinh-examples/main/panwuyun.js' ref/panwuyun.js
dl 'https://raw.githubusercontent.com/mozillazg/pinyin-data/master/pinyin.txt' data/pinyin.txt
# 神經重建模型用的粵／日／韓／越漢字音（只留 Unihan_Readings.txt）
mkdir -p data/unihan
dl 'https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip' data/unihan/Unihan.zip
if unzip -o -q data/unihan/Unihan.zip Unihan_Readings.txt -d data/unihan; then rm -f data/unihan/Unihan.zip; fi
echo DONE
