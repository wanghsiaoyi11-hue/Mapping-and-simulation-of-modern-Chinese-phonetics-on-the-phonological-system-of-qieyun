(function () {
  'use strict';
  var 範例 = ['中', '東', '學', '行', '重', '弓', '卑', '入', '雨', '知'];
  var 重紐表 = { A: '重紐A', B: '重紐B', C: '非重紐' };

  var $ = function (id) { return document.getElementById(id); };
  var input = $('q'), form = $('form'), out = $('out'), status = $('status');
  var chips = $('chips'), actions = $('actions'), raw = $('raw'), topSel = $('top');

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }
  function section(title) {
    var box = el('section');
    box.appendChild(el('h3', null, title));
    return box;
  }
  function tok(text) { return el('span', 'tok', text); }
  function sep() { return el('span', 'sep', '｜'); }

  /* ---- 範例按鈕 ---- */
  範例.forEach(function (ch) {
    var b = el('button', null, ch);
    b.type = 'button';
    b.onclick = function () { input.value = ch; 送出(); };
    chips.appendChild(b);
  });

  form.onsubmit = function (e) { e.preventDefault(); 送出(); };
  topSel.onchange = function () { if (input.value.trim()) 送出(); };
  document.addEventListener('keydown', function (e) {
    if (e.key === '/' && document.activeElement !== input) { e.preventDefault(); input.focus(); }
  });

  function 送出() {
    var q = input.value.trim();
    if (!q) { input.focus(); return; }
    status.className = 'status busy';
    status.textContent = '正在反演…';
    $('go').disabled = true;
    fetch('/api?q=' + encodeURIComponent(q) + '&top=' + topSel.value)
      .then(function (r) { return r.json(); })
      .then(渲染)
      .catch(function (err) { status.className = 'status err'; status.textContent = '請求失敗：' + err; })
      .then(function () { $('go').disabled = false; });
  }

  var 最近 = null;

  function 渲染(d) {
    out.innerHTML = '';
    raw.hidden = true;
    if (!d.ok) {
      status.className = 'status err';
      status.textContent = d.error || '無法處理該輸入';
      actions.hidden = true;
      最近 = null;
      return;
    }
    最近 = d;
    var n = d.項目.length;
    status.className = 'status';
    status.textContent = '「' + d.查詢 + '」共 ' + n + ' 個標準讀音' + (n > 1 ? '，逐讀音各出一份' : '');
    actions.hidden = false;
    d.項目.forEach(function (it) { out.appendChild(卡片(it)); });
  }

  function 卡片(it) {
    var card = el('article', 'card');

    var head = el('div', 'card-head');
    var syll = el('div', 'syll');
    syll.appendChild(el('span', 'big', it.現代音.拼音));
    syll.appendChild(el('span', 'norm', it.現代音.規範));
    syll.appendChild(el('span', 'call', it.現代音.四呼));
    if (it.字) syll.appendChild(el('span', 'call', '字「' + it.字 + '」'));
    head.appendChild(syll);

    var score = el('div', 'score');
    score.appendChild(el('span', 'num', it.可信度.總分.toFixed(1)));
    var g = el('span', 'grade g-' + it.可信度.等級, it.可信度.等級);
    score.appendChild(g);
    head.appendChild(score);
    card.appendChild(head);

    /* 一 音節拆解 */
    var s1 = section('一　現代標準音拆解');
    var t = it.現代音.拆解;
    var kv = el('dl', 'kv');
    function row(k, v) { kv.appendChild(el('dt', null, k)); kv.appendChild(el('dd', null, v)); }
    var f = t.聲母特徵;
    row('聲母', t.聲母 + '　' + f.部位 + '·' + f.方法 + '·' + f.送氣 + '·' + f.清濁);
    var r = t.韻母特徵;
    row('韻母', t.韻母 + '　韻頭 ' + r.韻頭 + '｜韻腹 ' + r.韻腹 + '｜韻尾 ' + r.韻尾 + '　' + r.四呼);
    row('聲調', t.調.調類 + '（' + t.調.調值 + '）');
    s1.appendChild(kv);
    card.appendChild(s1);

    /* 二 候選表 */
    var s2 = section('二　候選中古音音素張量（按後驗排序，共 ' + it.候選.length + ' 個）');
    var wrap = el('div', 'tbl-wrap');
    var table = el('table', 'tbl');
    var thead = el('thead');
    var hr = el('tr');
    ['#', '音韻地位', '聲母', '等', '呼', '韻系', '調', '重紐', '後驗', '王力', '白一平', '潘悟雲'].forEach(function (h) {
      hr.appendChild(el('th', null, h));
    });
    thead.appendChild(hr);
    table.appendChild(thead);
    var tb = el('tbody');
    it.候選.forEach(function (c, i) {
      var tr = el('tr', i === 0 ? 'top' : null);
      var cells = [
        String(i + 1), c.音韻地位, c.聲母, c.等 + '等', c.呼 || '—', c.韻系 + '·' + c.韻目,
        c.調 + '聲', 重紐表[c.重紐] || '—', c.後驗.toFixed(3)
      ];
      cells.forEach(function (v) { tr.appendChild(el('td', null, v)); });
      ['王力', '白一平', '潘悟雲'].forEach(function (s) {
        tr.appendChild(el('td', 'ipa', c.擬音[s] || '—'));
      });
      tb.appendChild(tr);
    });
    table.appendChild(tb);
    wrap.appendChild(table);
    s2.appendChild(wrap);
    card.appendChild(s2);

    /* 三 算子鏈 */
    if (it.候選.length) {
      var s3 = section('三　音變算子鏈（正演軌跡，反演取其原像）');
      var tr2 = el('div', 'trace');
      it.候選[0].軌跡.forEach(function (x) {
        var parts = x.split('：');
        var sp = el('span');
        sp.appendChild(el('b', null, parts[0] + '：'));
        sp.appendChild(document.createTextNode(parts[1] || ''));
        tr2.appendChild(sp);
      });
      s3.appendChild(tr2);
      var k = el('div', 'small');
      k.style.marginTop = '8px';
      k.style.color = '#6b7280';
      k.textContent = '反演原像　' + Object.keys(it.原像統計).map(function (key) {
        var d = it.原像統計[key];
        return key + '{' + Object.keys(d).map(function (kk) { return kk + d[kk]; }).join(' ') + '}';
      }).join('｜');
      s3.appendChild(k);
      card.appendChild(s3);
    }

    /* 四 廣韻 */
    var s4 = section('四　《廣韻》實證與判定');
    if (!it.字) {
      s4.appendChild(el('div', 'small', '輸入爲音節，無字可查；上表以規則原像爲準。'));
    } else if (!it.廣韻.length) {
      s4.appendChild(el('div', 'small', '「' + it.字 + '」不見於《廣韻》，下列判定僅爲規則推定。'));
    } else {
      var list = el('div', 'list');
      it.廣韻.forEach(function (r0) {
        var item = el('div', 'item');
        item.appendChild(el('span', 'fanqie', r0.字頭 + '　' + r0.反切));
        item.appendChild(el('span', 'pos', r0.音韻地位));
        item.appendChild(el('span', 'small', '小韻「' + r0.小韻 + '」·' + r0.韻目原貌));
        item.appendChild(el('span', 'small', '規則應讀 ' + r0.規則應讀));
        var cls = r0.狀態 === '相符' ? 'b-ok' : (r0.狀態 === '另一讀音' ? 'b-alt' : 'b-bad');
        var label = r0.狀態 === '相符' ? '✓ 相符' : (r0.狀態 === '另一讀音' ? '本字另一讀音' : '✗ 今讀例外');
        item.appendChild(el('span', 'badge ' + cls, label));
        list.appendChild(item);
      });
      s4.appendChild(list);
      var v = el('div', 'verdict');
      if (it.判定.有實證) {
        v.textContent = '以《廣韻》爲準：' + it.判定.韻書地位.join('、') +
          '；規則首選 ' + it.判定.首選 + (it.判定.相合 ? ' 與之相合。' : ' 與之不合，當從韻書。');
      } else {
        v.textContent = '無韻書實證，僅給出規則推定。';
      }
      s4.appendChild(v);
    }
    card.appendChild(s4);

    /* 五 可信度 */
    var s5 = section('五　可信度評估鏈');
    it.可信度.檢查點.forEach(function (c) {
      var row = el('div', 'check');
      row.appendChild(el('span', 'name', c.名稱));
      var bar = el('div', 'bar');
      var fill = el('i');
      fill.style.width = Math.max(0, Math.min(1, c.得分)) * 100 + '%';
      bar.appendChild(fill);
      row.appendChild(bar);
      row.appendChild(el('span', 'val', (c.得分 * 100).toFixed(0)));
      s5.appendChild(row);
      var why = el('div', 'why', c.證據);
      why.style.margin = '-4px 0 10px 98px';
      why.style.fontSize = '12.5px';
      why.style.color = '#8a8377';
      s5.appendChild(why);
    });
    card.appendChild(s5);

    /* 六 神經推演（有模型時） */
    if (it.推演) card.appendChild(推演區(it.推演));

    return card;
  }

  function 推演區(推) {
    var s = section('六　神經音素推演（模型預測，非查表）');

    var 頭 = el('div', 'item');
    頭.appendChild(el('span', 'ipa', '／' + 推.音素 + '／'));
    頭.appendChild(el('span', 'small', '槽位熵 ' + 推.熵.toFixed(3)));
    var 表 = el('span', 'meter');
    var 條 = el('i');
    條.style.width = Math.round(推.可信度 * 100) + '%';
    表.appendChild(條);
    頭.appendChild(表);
    var 首候 = 推.候選 && 推.候選.length ? 推.候選[0] : null;
    頭.appendChild(el('span', 'small', '判別器 ' + (首候 ? 首候.判別器.toFixed(3) : '—')));
    s.appendChild(頭);

    s.appendChild(el('div', 'small', '候選依「後驗 × 判別器」綜合排序；判別器 = 該重建像真實擬音的程度。'));

    var 分布 = el('div', 'dist');
    Object.keys(推.槽分布).forEach(function (k) {
      var 行 = el('div', 'k', k);
      分布.appendChild(行);
      var 盒 = el('div', 'v');
      推.槽分布[k].forEach(function (v) {
        var sp = el('span');
        sp.appendChild(document.createTextNode(v.符號));
        var b = el('b', null, v.機率.toFixed(2));
        sp.appendChild(b);
        盒.appendChild(sp);
      });
      分布.appendChild(盒);
    });
    s.appendChild(分布);

    if (推.候選 && 推.候選.length) {
      var 列 = el('div', 'list');
      推.候選.forEach(function (c, i) {
        var 行 = el('div', 'item');
        行.appendChild(el('span', 'badge b-ok', String(i + 1)));
        行.appendChild(el('span', 'ipa', '／' + c.音素 + '／'));
        行.appendChild(el('span', 'small', '後驗 ' + c.後驗.toFixed(4)));
        行.appendChild(el('span', 'small', '判別器 ' + c.判別器.toFixed(3)));
        列.appendChild(行);
      });
      s.appendChild(列);
    }

    var 歸因 = 推.變體歸因 || {};
    var 鍵 = Object.keys(歸因);
    if (鍵.length) {
      var 名 = { zh: '普通話', yue: '粵語', ja: '日語漢音', ko: '朝鮮漢字音', vi: '越南漢越音' };
      var tr = el('div', 'trace');
      鍵.forEach(function (k) {
        var sp = el('span');
        sp.appendChild(el('b', null, (名[k] || k) + ' '));
        var v = 歸因[k];
        sp.appendChild(document.createTextNode(v >= 0 ? '−' + v.toFixed(2) : '+' + Math.abs(v).toFixed(2)));
        tr.appendChild(sp);
      });
      s.appendChild(el('div', 'small', '語源歸因（去掉該語源後，首選重建的對數機率下降量）'));
      s.appendChild(tr);
    }

    s.appendChild(el('div', 'small',
      '輸入只有各語源的現代讀音，不含反切、音韻地位或任何擬音；標籤爲王力《漢語史稿》重建，供監督訓練。'));
    return s;
  }

  /* ---- 工具列 ---- */
  $('btnText').onclick = function () {
    var q = input.value.trim();
    if (!q) return;
    fetch('/api/text?q=' + encodeURIComponent(q) + '&top=' + topSel.value)
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d.ok) { status.className = 'status err'; status.textContent = d.error; return; }
        raw.hidden = false;
        raw.textContent = d.text;
        raw.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      });
  };

  $('btnJson').onclick = function () {
    if (!最近) return;
    var text = JSON.stringify(最近.項目, null, 2);
    var done = function () {
      status.className = 'status';
      status.textContent = '已複製 JSON（' + text.length + ' 字元）';
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { 顯示JSON(text); });
    } else { 顯示JSON(text); }
    function 顯示JSON(t) { raw.hidden = false; raw.textContent = t; done(); }
  };
})();
