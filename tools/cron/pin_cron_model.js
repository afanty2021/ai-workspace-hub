#!/usr/bin/env node
// cron 模型面钉档副本生成器（2026-12-30，Q-20261230-01；被 run_zcode_prompt.sh 调用）
// 用法: pin_cron_model.js <src> <dst> <providerId> <modelId> [reasoningLevel]
//
// 背景：无头 -p 无 --model flag（CLI 0.18.4 实测）、也无 ZCODE_MODEL env，宿主缺省
// 模型的落点=personal provider config 信封内 config.defaultModelSelection（bundle
// 证据：server-core.js「parsed.config.defaultModelSelection」与
// 「(await this.#personal.read()).defaultModelSelection」）。本脚本读宿主
// ~/.zcode/v2/provider_config.json，在 config 层注入/覆盖 defaultModelSelection
// ={providerId, modelId, options:{reasoningLevel}}，写 0600 副本——wrapper 把
// ZCODE_PERSONAL_PROVIDER_CONFIG_FILE 指到副本，钉档只作用于 launchd 无头会话，
// 交互会话仍读原文件不受影响。
//
// 硬约束：副本含明文 apiKey（继承自 src），必须留在 ~/.zcode/ 下，严禁写进仓内。
// 校验：providerId 必须已在 config.providerOrder——钉到不存在的 provider 是静默
// 无效钉档，显式拦下（wrapper 侧退回宿主缺省，可用性优先）。
"use strict";
const fs = require("fs");
const path = require("path");

const args = process.argv.slice(2);
if (args.length < 4) {
  console.error(
    "用法: pin_cron_model.js <src> <dst> <providerId> <modelId> [reasoningLevel]");
  process.exit(2);
}
const [src, dst, providerId, modelId, level] = args;

let raw;
try {
  raw = fs.readFileSync(src, "utf8");
} catch (e) {
  console.error("src 不可读: " + e.message);
  process.exit(3);
}
let doc;
try {
  doc = JSON.parse(raw);
} catch (e) {
  console.error("src 非 JSON: " + e.message);
  process.exit(3);
}
const cfg = doc && typeof doc === "object" && doc.config &&
  typeof doc.config === "object" ? doc.config : null;
if (!cfg || !Array.isArray(cfg.providerOrder)) {
  console.error("信封结构不符（缺 config.providerOrder）");
  process.exit(4);
}
if (!cfg.providerOrder.includes(providerId)) {
  console.error(
    "providerId 不在 providerOrder: " + providerId +
    " ∈ [" + cfg.providerOrder.join(", ") + "]");
  process.exit(5);
}
// r9 M-5：dst 守卫——拒绝原地覆写宿主 config（dst===src）与 apiKey 入仓
// （dst 位于仓内）。硬约束：副本含明文 apiKey，必须留在仓外（头注 :14）。
const repoRoot = path.resolve(__dirname, "..", "..");
const srcAbs = path.resolve(src);
const dstAbs = path.resolve(dst);
if (dstAbs === srcAbs) {
  console.error("dst 与 src 同一路径——拒绝原地覆写宿主 config: " + dst);
  process.exit(7);
}
if (dstAbs === repoRoot || dstAbs.startsWith(repoRoot + path.sep)) {
  console.error("dst 位于仓内——副本含明文 apiKey 严禁入仓: " + dst);
  process.exit(7);
}
const selection = { providerId: providerId, modelId: modelId };
if (level) selection.options = { reasoningLevel: level };
cfg.defaultModelSelection = selection;
try {
  fs.writeFileSync(dst, JSON.stringify(doc, null, 2) + "\n", { mode: 0o600 });
  fs.chmodSync(dst, 0o600);
} catch (e) {
  console.error("dst 写入失败: " + e.message);
  process.exit(6);
}
console.log(
  "cron 模型面副本已生成: provider=" + providerId + " model=" + modelId +
  (level ? " level=" + level : "") + " -> " + dst);
