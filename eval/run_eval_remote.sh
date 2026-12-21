#!/bin/bash
# 在 ECS 上跑评测集（用本机 127.0.0.1:8010）
K=$(grep -m1 '^API_KEY=' /opt/finops/.env | cut -d= -f2- | tr -d '"')
