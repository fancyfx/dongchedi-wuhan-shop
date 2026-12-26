# 武汉店节假日家庭用车榜 V5

只维护一张推荐榜，面向低频用车、家庭出行和长途自驾。按含服务费全款不超过 6 万元、表显不超过 10 万公里、首次登记不超过 10 年筛选懂车帝武汉店（118608）本店自营车。保险及交车后整备另核。

## 阅读结果

[推荐榜](data/listings-ranked.json) 只展示通过检查的前 30 辆。看板支持预算筛选、横向对比、查看单车检测图注和各项加权分。价格排序只改变浏览顺序。

- [复检清单](data/listings-review.json) 按 SKU 排列，只列待确认事项，不给名次。
- [数据问题](data/data-issues.json) 保留参数缺失或配置覆盖不足的车辆。
- [完整库存](data/listings-filtered.json) 包含检测证据、未展示的车辆和排除原因。门店实时状态可能已变化，约看前再核实。
- [模型说明](docs/ranking-v5.md) 列出权重、风险规则、参数来源和限制。

## 使用

```bash
# 更新武汉店现车并重新评分
python3 scripts/daily_ingest.py

# 使用已保存的单车证据离线重算
python3 scripts/rerank_v2.py

# 回归测试
python3 -m pytest -q scripts/tests

# 构建看板
cd dashboard
npm ci
npx tsc --noEmit
npm run build
```

两个入口使用同一评分和导出流程。旧版没有检测证据的库存需先运行每日入库。推荐数据统一读取 `/data/listings-ranked.json`，旧通勤榜、交叉名次及分榜文件已移除。
