(function () {
    'use strict';
    var root = document.querySelector('.ix-armory');
    if (!root || root.querySelector('.ix-find')) return;
    var data = root.querySelector('.ix-data[data-items]');
    if (!data) return;
    var api = new mw.Api(), active = -1, timer, matches = [];
    var items = JSON.parse(data.dataset.items).map(function (row) {
        return {title:row[0], key:row[0].toLowerCase(), file:row[1], removed:row[2]};
    });
    if (!items.length) return;
    var cache = Object.create(null);
    function make(parent, tag, cls, text) {
        var node = document.createElement(tag);
        node.className = cls;
        if (text) node.textContent = text;
        parent.appendChild(node);
        return node;
    }
    var bar = make(root, 'div', 'ix-find');
    root.insertBefore(bar, root.firstChild);
    var field = make(bar, 'div', 'ix-field');
    var input = make(field, 'input', 'ix-query');
    input.type = 'search';
    input.autocomplete = 'off';
    input.spellcheck = false;
    input.placeholder = 'Search items by name';
    input.setAttribute('aria-label', input.placeholder);
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-controls', 'ix-options');
    input.setAttribute('aria-expanded', 'false');
    var popup = make(field, 'div', 'ix-popup');
    popup.hidden = true;
    var list = make(popup, 'div', 'ix-options');
    list.id = 'ix-options';
    list.setAttribute('role','listbox');
    list.setAttribute('aria-label','Matching items');
    var note = make(popup, 'div', 'ix-note');
    note.setAttribute('role','status');
    make(bar,'a','ix-browse','Browse A–Z ↓').href = '#Item_directory';
    function close() {
        clearTimeout(timer);
        active = -1;
        popup.hidden = true;
        input.setAttribute('aria-expanded','false');
        input.removeAttribute('aria-activedescendant');
    }
    function paint(box, url) {
        if (!url || !box.isConnected) return;
        var img = document.createElement('img');
        img.alt = '';
        img.onload = function () { box.textContent = ''; box.appendChild(img); };
        img.src = url;
    }
    function icons(rows) {
        var pending = [];
        rows.forEach(function (row) {
            if (row.file in cache) paint(row.box, cache[row.file]);
            else pending.push(row.file);
        });
        if (!pending.length) return;
        timer = setTimeout(function () {
            mw.libs.erenshorApi.get(api,{action:'query',prop:'imageinfo',titles:pending.join('|'),
                iiprop:'url',iiurlwidth:72,formatversion:2}).then(function (data) {
                data.query.pages.forEach(function (p) {
                    var info = p.imageinfo && p.imageinfo[0];
                    cache[p.title] = info ? info.thumburl || info.url : '';
                });
                rows.forEach(function (row) {
                    if (pending.indexOf(row.file) >= 0) paint(row.box,cache[row.file]);
                });
            }).catch(function () {
                // Links and keyboard selection remain usable without thumbnails.
                if (rows.some(function (row) { return row.box.isConnected; })) note.textContent = 'Icons unavailable. Choose an item by name.';
            });
        },140);
    }
    function show() {
        close();
        var typed = input.value.trim(), q = typed.toLowerCase();
        if (!q) return;
        popup.hidden = false;
        input.setAttribute('aria-expanded','true');
        list.textContent = '';
        matches = [];
        var groups = [[],[],[],[]];
        items.forEach(function (item) {
            var i = item.key.indexOf(q);
            if (i < 0) return;
            if (item.title === typed) {
                groups[0].unshift(item);
                return;
            }
            groups[item.key === q ? 0 : i === 0 ? 1 : /[\s-]/.test(item.key[i-1]) ? 2 : 3].push(item);
        });
        var found = [].concat.apply([],groups);
        var rows = [];
        found.slice(0,8).forEach(function (item,i) {
            var a = make(list,'a','ix-option');
            a.href = mw.util.getUrl(item.title);
            a.tabIndex = -1;
            a.id = 'ix-result-' + i;
            a.setAttribute('role','option');
            a.setAttribute('aria-selected','false');
            matches.push(a);
            var box = make(a,'span','ix-icon','◇');
            box.setAttribute('aria-hidden','true');
            if (item.file) rows.push({box:box,file:'File:' + item.file});
            var label = make(a,'span','ix-label');
            var at = item.key.indexOf(q);
            label.appendChild(document.createTextNode(item.title.slice(0,at)));
            make(label,'strong','ix-match',item.title.slice(at,at+q.length));
            label.appendChild(document.createTextNode(item.title.slice(at+q.length)));
            if (item.removed) make(label,'small','ix-removed',' (removed)');
        });
        list.scrollTop = 0;
        icons(rows);
        note.textContent = !found.length ? 'No matching items. Try a shorter name.' :
            (found.length > 8 ? 'Showing 8 of ' : '') + found.length + (found.length === 1 ? ' item' : ' items');
    }
    input.addEventListener('focus',show);
    input.addEventListener('input',show);
    input.addEventListener('keydown',function (e) {
        if (e.isComposing) return;
        if (e.key === 'Escape' && !popup.hidden) { e.preventDefault(); close(); return; }
        if (e.key === 'Enter' && !popup.hidden && matches.length) {
            e.preventDefault();
            matches[Math.max(0,active)].click();
            return;
        }
        if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
        if (popup.hidden) show();
        if (!matches.length || popup.hidden) return;
        e.preventDefault();
        if (active >= 0) matches[active].setAttribute('aria-selected','false');
        active = e.key === 'ArrowDown' ? (active+1)%matches.length :
            (active <= 0 ? matches.length-1 : active-1);
        var a = matches[active];
        a.setAttribute('aria-selected','true');
        input.setAttribute('aria-activedescendant',a.id);
        a.scrollIntoView({block:'nearest'});
    });
    list.addEventListener('mousedown',function (e) { e.preventDefault(); });
    field.addEventListener('focusout',function (e) { if (!field.contains(e.relatedTarget)) close(); });
    document.addEventListener('pointerdown',function (e) { if (!field.contains(e.target)) close(); });
    input.addEventListener('click',function () { if (popup.hidden) show(); });
})();
