# 🧠 Synapse — 第二大脑

欢迎来到你的自进化 AI 知识库。

## 快捷入口

- 📥 [[meta/reading-list|待读清单]] — AI 推荐等待你筛选的文章
- 🧠 [[meta/glossary|概念词典]] — AI 自动维护的知识索引
- 🔍 [[meta/knowledge-gaps|知识缺口]] — AI 分析你该学什么
- 📊 [[meta/learning-stats|学习统计]]

## 最近摄入

```dataview
TABLE dateformat(file.cday, "yyyy-MM-dd") as Created, status, digest_level
FROM "inbox" OR "notes"
SORT file.cday DESC
LIMIT 10
```

## 需要消化

```dataview
TABLE difficulty, digest_level, last_reviewed
FROM "notes"
WHERE digest_level < 3
SORT last_reviewed ASC
LIMIT 10
```

## 本周摘要

- [[weekly/2026-W23|Week 23 摘要]]
