// 全站锚点有效性闸门（2026-10-30，体检抓到 5 条落空）。
//
// ## 为什么需要这一条
//
// 站内深链接写成 `[…](目标.md#锚点标题)`，锚点是**人按标题手写的**，而 id 是
// 构建期从标题算出来的。两者只要有一步不一致，链接就会「跳到目标页、但停在页首」——
// 页面能开、不报 404、构建零错误、测试全绿，**只有真点一下才发现没定位**。
//
// 2026-10-30 体检抓到的两个真实成因（都已修）：
//   ① 标题里的英文双引号被 marked 转成 `&quot;`，剥标签后字面 `quot` 进了 slug
//      ⇒ id 是 `…-quot-最高阶-quot-…`，而链接只写了 `…-最高阶-…`；
//   ② 标题里的 `$u_k\%$` 把纯文本投影 `uk` 拼进了 slug
//      ⇒ id 是 `…-与-uk-一个量的三种叫法`，而链接只写了 `…-与-一个量的三种叫法`。
//
// 判据：产物里每个 `href="X#Y"`，Y 必须在目标页里存在 `id="Y"`。
// 同页锚点（`#Y`）也查——那是目录与「回到顶部」用的。

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DIST = path.join(HERE, '../dist');

function walkHtml(dir, out = []) {
  for (const name of readdirSync(dir)) {
    const p = path.join(dir, name);
    const st = statSync(p);
    if (st.isDirectory()) walkHtml(p, out);
    else if (name.endsWith('.html')) out.push(p);
  }
  return out;
}

test('产物里每个锚点链接都能落到真实 id 上', () => {
  assert.ok(existsSync(DIST), 'dist 不存在——先跑 node build.mjs');
  const cache = new Map();
  const htmlOf = (p) => {
    if (!cache.has(p)) cache.set(p, readFileSync(p, 'utf8'));
    return cache.get(p);
  };
  const bad = [];
  for (const file of walkHtml(DIST)) {
    const s = htmlOf(file);
    for (const m of s.matchAll(/href="([^"]*)#([^"]+)"/g)) {
      const target = m[1];
      if (/^(https?:)?\/\//.test(target)) continue;
      const anchor = decodeURIComponent(m[2]);
      let tgt;
      if (target === '') tgt = file;
      else {
        tgt = path.normalize(path.join(path.dirname(file), decodeURIComponent(target)));
        if (!tgt.endsWith('.html')) tgt = path.join(tgt, 'index.html');
      }
      if (!existsSync(tgt)) {
        bad.push(`${path.relative(DIST, file)} → 目标页不存在：${target}`);
        continue;
      }
      if (!htmlOf(tgt).includes(`id="${anchor}"`)) {
        bad.push(`${path.relative(DIST, file)} → #${anchor} 在 ${path.basename(tgt)} 里不存在`);
      }
    }
  }
  const uniq = [...new Set(bad)];
  assert.deepEqual(uniq, [], `这些锚点链接点了不会定位：\n${uniq.slice(0, 20).join('\n')}`);
});
