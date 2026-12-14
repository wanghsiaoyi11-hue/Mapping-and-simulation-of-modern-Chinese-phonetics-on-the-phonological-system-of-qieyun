import TshetUinh from "tshet-uinh";
import { 推導方案 } from "tshet-uinh-deriver-tools";
import fs from "node:fs";

import { fileURLToPath } from "node:url";
const ROOT = fileURLToPath(new URL("../../", import.meta.url)).replace(/[\\/]+$/, "");
const positions = JSON.parse(fs.readFileSync(ROOT + "/data/positions.json", "utf8"));

const make = (file, options) => {
  const code = fs.readFileSync(ROOT + "/ref/" + file, "utf8");
  const raw = new Function("TshetUinh", "選項 = {}", "音韻地位", "字頭 = null", code)
    .bind(undefined, TshetUinh);
  return new 推導方案(raw)(options);
};

const derivePth = make("putonghua.js", { 標調方式: "數字", 更多選項: true, 清聲母入聲調分派層次: "皆派入陰平", 常母平聲陰聲韻聲母和船母平聲聲母: "sh" });
const deriveWl  = make("wangli.js", { 音標體系: "國際音標（通用）", 聲調記法: "不標", 擬音版本: "漢語史稿" });
const deriveBx  = make("baxter.js", { 版本: "2014" });
const derivePw  = make("panwuyun.js", { 版本: "2023：漢語古音手冊", 聲調記號: "隱藏" });

const from = TshetUinh.音韻地位.from描述;
const out = {};
const errs = [];
for (const pos of positions) {
  try {
    const p = from(pos);
    out[pos] = {
      putonghua: derivePth(p),
      wangli: deriveWl(p),
      baxter: deriveBx(p),
      panwuyun: derivePw(p),
      miao: p.描述,
    };
  } catch (e) { errs.push([pos, String(e.message).slice(0, 80)]); }
}
fs.writeFileSync(ROOT + "/data/oracle.json", JSON.stringify(out, null, 0));
console.log("positions", positions.length, "derived", Object.keys(out).length, "errors", errs.length);
if (errs.length) console.log(JSON.stringify(errs.slice(0, 8)));
const sample = ["端一東平", "曉合三C虞平", "幫三A仙平", "見四蕭平", "日三B脂去"];
for (const s of sample) console.log(s, "->", JSON.stringify(out[s]));
