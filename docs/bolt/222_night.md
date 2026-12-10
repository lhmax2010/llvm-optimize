# 222 · 技能收尾、PS2 QB 与 PGO 匹配度量

A 已完成，技能提交 `58f5ce4eeb001e702323fd60328d3cfe80adfb20`，测试 112/112。B 正在审计 QB 1255391 和 1255392，C 正在验证度量方法，D 等待 C 和资源准入。 [A 测试原文](../../tools/bolt/results/task222/skill-tests.txt)

## A · 维护技能

统一非空 LLVM 版本的精确字符串比较，保留 `22.1.8.1` 和 `22.1.8~rc1`。导出标签将 Git 不允许的版本字符转义，RPM 和 manifest 继续使用原始版本。Native Server 与 ClineSR 的验证输入固定为 365211 PS2，提交 `67192b4ef0f409fe1853cb4f503f40ac4acebda0`，ref 为 `refs/changes/11/365211/2`。启动器在本地缺少该提交时按 ref 获取并核对完整提交号。 [技能入口](../../tools/skills/tizen-llvm-offline-profile/SKILL.md) · [新主机指南](../../tools/skills/tizen-llvm-offline-profile/references/new-host.md)
