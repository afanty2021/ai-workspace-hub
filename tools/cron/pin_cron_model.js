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
// r9 M-5：dst 守卫——拒绝原地覆写宿主 config（dst 同体于 src）与 apiKey 入仓
// （dst 位于仓内）。硬约束：副本含明文 apiKey，必须留在仓外（头注 :14）。
// r9 复查 M-1（2027-01-01）：纯字串比较不解析 symlink，两形态绕过已实证——
// ①macOS /tmp→/private/tmp 前缀差异（node 对 __dirname realpath 而 dst 只
// resolve）令 dst 指仓内仍放行写入；②dst 为指向 src 的 symlink 被字串比较
// 放行、writeFileSync 跟随 symlink 原地覆写 src。修根过程第三形态（协调者
// 本机实证）：macOS 大小写不敏感卷上 symlink 目标串的大小写拼法可与 realpath
// 规范形不同（/Users/berton/github vs /Users/berton/Github）——字串前缀比对
// 依旧漏判。终案=语义判定双免疫：dst 已存在（含 symlink）解析到真实目标、
// 不存在则对存在的最深祖先目录 realpath 再拼尾段（祖先链断时回退词法）；
// 同体与仓内判定以 dev+ino 比对承重、字串比对只作快路径。
const srcReal = fs.realpathSync(src);
let dstReal;
try {
  dstReal = fs.realpathSync(dst);
} catch (_e) {
  let parentReal;
  try {
    parentReal = fs.realpathSync(path.dirname(dst));
  } catch (_e2) {
    parentReal = path.resolve(path.dirname(dst)); // 祖先链断（坏 symlink）：词法回退，写入自然失败
  }
  dstReal = path.join(parentReal, path.basename(dst));
}
const repoRoot = fs.realpathSync(path.resolve(__dirname, "..", ".."));
const repoSt = fs.statSync(repoRoot);
function sameFileAsSrc() {
  if (dstReal === srcReal) return true;
  try {
    const a = fs.statSync(srcReal);
    const b = fs.statSync(dstReal);
    return a.dev === b.dev && a.ino === b.ino;
  } catch (_e) {
    return false; // dst 尚不存在：谈不上同体
  }
}
function insideRepo() {
  if (dstReal === repoRoot || dstReal.startsWith(repoRoot + path.sep)) return true;
  try {
    const st = fs.statSync(dstReal);
    if (st.dev === repoSt.dev && st.ino === repoSt.ino) return true; // dst 即仓目录本身
  } catch (_e) { /* dst 不存在：跳过同目录判定 */ }
  let cur = path.dirname(dstReal); // 祖先链 dev+ino 比对：大小写/symlink 双免疫
  for (let hops = 0; hops < 64; hops++) {
    let st;
    try {
      st = fs.statSync(cur);
    } catch (_e) {
      return false; // 祖先不可达：按不在仓内处理（写入自会失败）
    }
    if (st.dev === repoSt.dev && st.ino === repoSt.ino) return true;
    const parent = path.dirname(cur);
    if (parent === cur) return false;
    cur = parent;
  }
  return false;
}
if (sameFileAsSrc()) {
  console.error("dst 与 src 同一路径——拒绝原地覆写宿主 config: " + dst);
  process.exit(7);
}
if (insideRepo()) {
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
