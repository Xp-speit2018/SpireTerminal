# 战后效果覆盖检查

检查对象为游戏 v0.115.0（5b7e59a8）和仓库内 CombatSolver.dll（SHA256 前缀 71107AE56A6D84D5）。这是静态检查，附一场战士实测。未对下列所有组合做实战验证。

## 检查边界

引擎的 AfterCombatEnd、AfterCombatVictoryEarly、AfterCombatVictory 共涉及 45 种遗物、4 种能力和 1 张卡，按类去重。还需单独检查奖励生成，因为熔岩灯等在修改奖励时才生效。求解器枚举有物品 ID 只表示认识该物品。判断是否影响路线还应查 HotRelics.HandleAfterCombatEnd、HotRootBuilder.CapturePostCombatRelicHeal、HotCombatEngine.ComputePostCombatRelicHeal、HotRouteQuality、GrowthOpportunityPolicy 和 RelicCounterCatalog.UnavailableReason。

## 影响方案比较

- 熔岩灯。引擎 AfterDamageReceived 要求玩家在战斗房间受到正的未格挡伤害，排除 Unblockable。TryModifyCardRewardOptionsLate 再决定升级。未发现求解器单独跟踪这项资格或给奖励升级估值。净生命相同不代表资格相同。
- 天选芝士。AfterCombatEnd 调用 GainMaxHp。未见它进入战后生命预测。检查与带骨肉半血阈值、回血封顶的交互时应按引擎顺序执行。战士第 24 层样本从 70/81 损失 14，求解器预报燃烧之血 +6，实际 63/82，历史总回血 7。
- 燃烧之血、黑暗之血、带骨肉已进入回血模型。路线评分存在单独的 RankedPostCombatRelicHeal，不能用界面回血数字反推评分。实时预览按开战快照计算，最终值来自 SolverResult，战中改变遗物状态时仍需对照验证。
- 狩猎、王国资产、禁忌魔典、疯狂科学的改善有成长目标入口。目标受策略和预算控制，不能等同于对具体奖励、删牌或随机升级对象估值。白兽雕像有药水预测入口。

## 通常不改变本场选路

未见下列效果完整进入战后预测。多为固定进度，通常只需结算后展示引擎记录。

- 钓鱼竿、战锤、佩尔之牙、愧疚改变牌组。
- 石之剑、玩具盒、南瓜蜡烛、旺购神秘券推进计数、替换、融化、熄灭或发奖。
- 黑星、白星、转经轮、紫水晶茄子、熔岩石等修改奖励数量。吃不完的糖、三种蛋、白银熔炉、羽翼护符、亮片等修改内容。未发现完整的奖励池估值。
- 其他大量战后钩子清理状态、回合计数或显示，不应按缺失的长期收益处理。

## 回归建议

比较同净生命但受伤资格不同的路线，单测不可格挡损血。再测奇偶最大生命、半血临界、接近满血、蜡制遗物到期和多回血源组合。分别记录实时、冻结、最终方案与实际引擎历史。只使用当前战斗快照，避免在搜索中重放整局。
