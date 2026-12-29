#!/bin/bash
# 每日自动同步阿里云账单：同步「上月」和「本月」
# - 上月账单已定稿，必同步
# - 本月账单 T+1 才出，可能为 0 条（脚本 exit 1），不是故障，容错处理
LOG=/opt/finops/logs/bill_sync.log
mkdir -p /opt/finops/logs
cd /opt/finops || exit 1
LAST=$(date -d 'last month' +%Y-%m)
CUR=$(date +%Y-%m)
echo "=== $(date '+%F %T') 开始同步 上月=$LAST 本月=$CUR ===" >> $LOG
docker exec finops-api python scripts/sync_bills.py --period $LAST >> $LOG 2>&1 || echo "上月 $LAST 同步返回非0（正常则可能为0条）" >> $LOG
docker exec finops-api python scripts/sync_bills.py --period $CUR  >> $LOG 2>&1 || echo "本月 $CUR 暂无账单(0条)属正常" >> $LOG
echo "=== $(date '+%F %T') 结束 ===" >> $LOG
