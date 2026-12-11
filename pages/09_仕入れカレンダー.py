import calendar as _cal
import streamlit as st
from datetime import date, timedelta
from utils.notion_sync import (
    load_purchase_schedules,
    save_purchase_schedule,
    update_purchase_schedule_item,
    delete_purchase_schedule_item,
    mark_purchase_schedule_received,
)

st.set_page_config(page_title="仕入れカレンダー", page_icon="📦", layout="wide")
st.title("📦 仕入れカレンダー")
st.caption("仕入れ予定を登録・管理します")

# ─── 定数 ────────────────────────────────────────────────────
REPEAT_OPTIONS = ["なし", "毎週", "隔週", "毎月"]
TIME_OPTIONS   = ["指定なし", "午前中", "14〜16時", "16〜18時", "18〜20時", "19〜21時"]
UNIT_OPTIONS   = ["個", "袋", "箱", "パック", "束", "本", "kg", "g", "ケース", "その他"]

# ─── ヘルパー関数 ──────────────────────────────────────────────

def _to_date(val, default):
    if val:
        try:
            return date.fromisoformat(str(val)[:10])
        except Exception:
            pass
    return default


def _expand_to_month(item: dict, year: int, month: int) -> list[date]:
    """繰り返し予定をその月の日付リストに展開する。"""
    start_str = item.get("delivery_date", "")
    if not start_str:
        return []
    try:
        start = date.fromisoformat(start_str[:10])
    except Exception:
        return []

    repeat = item.get("repeat") or "なし"
    end_str = item.get("repeat_end", "")
    exclude_str = item.get("exclude_dates", "")

    excludes: set[date] = set()
    for s in (exclude_str or "").split(","):
        s = s.strip()
        if s:
            try:
                excludes.add(date.fromisoformat(s))
            except Exception:
                pass

    month_first = date(year, month, 1)
    month_last  = date(year, month, _cal.monthrange(year, month)[1])

    if repeat == "なし":
        if start.year == year and start.month == month and start not in excludes:
            return [start]
        return []

    try:
        repeat_end = date.fromisoformat(end_str[:10]) if end_str else month_last
    except Exception:
        repeat_end = month_last

    effective_end = min(repeat_end, month_last)
    if start > effective_end:
        return []

    result = []

    if repeat in ("毎週", "隔週"):
        interval = 7 if repeat == "毎週" else 14
        d = start
        if d < month_first:
            diff  = (month_first - d).days
            steps = diff // interval
            d = d + timedelta(days=interval * steps)
            if d < month_first:
                d += timedelta(days=interval)
        while d <= effective_end:
            if d >= month_first and d not in excludes:
                result.append(d)
            d += timedelta(days=interval)

    elif repeat == "毎月":
        day = start.day
        last_day = _cal.monthrange(year, month)[1]
        d = date(year, month, min(day, last_day))
        if start <= d <= effective_end and d not in excludes:
            result.append(d)

    return sorted(result)


def _build_entries(schedules: list[dict], year: int, month: int) -> dict[date, list[dict]]:
    result: dict[date, list[dict]] = {}
    for item in schedules:
        for d in _expand_to_month(item, year, month):
            result.setdefault(d, []).append(item)
    return result


def _calendar_html(entries_by_date: dict, year: int, month: int) -> str:
    today = date.today()
    day_names = ["日", "月", "火", "水", "木", "金", "土"]

    css = """
<style>
.cal-wrap{font-family:sans-serif;margin-bottom:8px}
.cal-table{width:100%;border-collapse:collapse;table-layout:fixed}
.cal-th{background:#2e7d32;color:#fff;text-align:center;padding:6px 2px;font-size:.85rem;font-weight:700}
.cal-th.sun{background:#c62828}.cal-th.sat{background:#1565c0}
.cal-td{border:1px solid #ddd;vertical-align:top;padding:4px;min-height:70px}
.cal-td.today{background:#e8f5e9}.cal-td.empty{background:#f9f9f9}
.day-num{font-weight:700;font-size:.82rem;margin-bottom:2px}
.day-num.sun{color:#c62828}.day-num.sat{color:#1565c0}
.cal-entry{background:#c8e6c9;border-radius:3px;padding:1px 4px;margin-bottom:2px;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:.7rem;cursor:default}
.cal-entry.recv{background:#e0e0e0;color:#9e9e9e;text-decoration:line-through}
.cal-more{color:#1565c0;font-size:.7rem}
</style>"""

    first_day  = date(year, month, 1)
    start_col  = (first_day.weekday() + 1) % 7
    days_in_month = _cal.monthrange(year, month)[1]

    header = "".join(
        f'<th class="cal-th{"" if 0 < i < 6 else " sun" if i == 0 else " sat"}">{n}</th>'
        for i, n in enumerate(day_names)
    )

    rows: list[str] = []
    current: list[str] = []

    for _ in range(start_col):
        current.append('<td class="cal-td empty"></td>')

    for day_num in range(1, days_in_month + 1):
        d   = date(year, month, day_num)
        dow = (d.weekday() + 1) % 7
        td_cls  = "cal-td today" if d == today else "cal-td"
        num_cls = "day-num sun" if dow == 0 else ("day-num sat" if dow == 6 else "day-num")

        entries = entries_by_date.get(d, [])
        inner   = f'<div class="{num_cls}">{day_num}</div>'

        for entry in entries[:3]:
            name     = entry.get("item_name", "")
            farmer   = entry.get("farmer", "")
            label    = f"{farmer} {name}".strip() if farmer else name
            repeat   = entry.get("repeat") or "なし"
            received = entry.get("status") == "受取済み"
            if received:
                entry_cls, prefix = "cal-entry recv", "✓ "
            else:
                entry_cls = "cal-entry"
                prefix    = "🔁 " if repeat != "なし" else ""
            safe = label.replace('"', '&quot;').replace('<', '&lt;')
            inner += f'<div class="{entry_cls}" title="{safe[:40]}">{prefix}{safe[:12]}</div>'

        if len(entries) > 3:
            inner += f'<div class="cal-more">+{len(entries) - 3}件</div>'

        current.append(f'<td class="{td_cls}">{inner}</td>')

        if len(current) == 7:
            rows.append("<tr>" + "".join(current) + "</tr>")
            current = []

    if current:
        while len(current) < 7:
            current.append('<td class="cal-td empty"></td>')
        rows.append("<tr>" + "".join(current) + "</tr>")

    return f"""{css}
<div class="cal-wrap">
<table class="cal-table">
<tr>{header}</tr>
{"".join(rows)}
</table>
</div>"""


# ─── 編集ダイアログ ───────────────────────────────────────────
@st.dialog("予定を編集する", width="large")
def _show_edit_dialog(item: dict):
    pid    = item["page_id"]
    repeat = item.get("repeat") or "なし"

    if repeat != "なし":
        st.warning("⚠️ 繰り返しの元予定全体が変わります")

    col1, col2 = st.columns(2)
    with col1:
        f_d  = st.date_input("届く日 *",  value=_to_date(item.get("delivery_date"), date.today()), key=f"dlg_d_{pid}")
        f_fm = st.text_input("農家名",     value=item.get("farmer") or "",              key=f"dlg_fm_{pid}")
        _qr  = item.get("quantity")
        f_q  = st.number_input("数量", value=int(float(_qr)) if _qr is not None else 1,
                               min_value=1, step=1, format="%d",                        key=f"dlg_q_{pid}")
    with col2:
        f_it  = st.text_input("品目 *",   value=item.get("item_name") or "",            key=f"dlg_it_{pid}")
        _ts   = item.get("time_range") or ""
        f_ti  = st.selectbox("時間帯", TIME_OPTIONS,
                             index=TIME_OPTIONS.index(_ts) if _ts in TIME_OPTIONS else 0,
                             key=f"dlg_ti_{pid}")
        _us   = item.get("unit") or ""
        f_un  = st.selectbox("単位", UNIT_OPTIONS,
                             index=UNIT_OPTIONS.index(_us) if _us in UNIT_OPTIONS else len(UNIT_OPTIONS) - 1,
                             key=f"dlg_un_{pid}")
        f_uo  = ""
        if f_un == "その他":
            f_uo = st.text_input("単位（自由入力）",
                                 value=_us if _us not in UNIT_OPTIONS else "",
                                 placeholder="例：樽、コンテナ",                         key=f"dlg_uo_{pid}")

    f_me = st.text_area("メモ（任意）", value=item.get("memo") or "", height=68,         key=f"dlg_me_{pid}")

    c3, c4 = st.columns(2)
    with c3:
        _rs  = item.get("repeat") or "なし"
        f_rp = st.selectbox("繰り返し", REPEAT_OPTIONS,
                            index=REPEAT_OPTIONS.index(_rs) if _rs in REPEAT_OPTIONS else 0,
                            key=f"dlg_rp_{pid}")
    with c4:
        f_re = st.date_input("繰り返し終了日（繰り返しの場合は必須）",
                             value=_to_date(item.get("repeat_end"), None),               key=f"dlg_re_{pid}")

    f_ex = st.text_input("除外日（YYYY-MM-DD をカンマ区切り）",
                         value=item.get("exclude_dates") or "",
                         placeholder="例：2026-12-25, 2027-01-01",                       key=f"dlg_ex_{pid}")

    def _clean_dlg():
        for k in list(st.session_state.keys()):
            if k.startswith("dlg_") and k.endswith(f"_{pid}"):
                st.session_state.pop(k, None)

    cs, cc = st.columns([2, 1])
    with cs:
        if st.button("💾 修正を保存する", use_container_width=True, type="primary", key=f"dlg_save_{pid}"):
            if not f_it:
                st.error("品目は必須です。")
            elif f_rp != "なし" and not f_re:
                st.error("繰り返しを設定する場合は「繰り返し終了日」が必須です。")
            else:
                time_val = "" if f_ti == "指定なし" else f_ti
                unit_val = f_uo.strip() if f_un == "その他" else f_un
                rend_str = str(f_re) if (f_rp != "なし" and f_re) else ""
                ok, err  = update_purchase_schedule_item(
                    page_id=pid,
                    item_name=f_it,
                    delivery_date=str(f_d),
                    time_range=time_val,
                    farmer=f_fm,
                    quantity=int(f_q),
                    unit=unit_val,
                    memo=f_me,
                    repeat=f_rp,
                    repeat_end=rend_str,
                    exclude_dates=f_ex,
                )
                if ok:
                    _clean_dlg()
                    load_purchase_schedules.clear()
                    st.rerun()
                else:
                    st.error(f"更新失敗: {err}")
    with cc:
        if st.button("キャンセル", use_container_width=True, key=f"dlg_cancel_{pid}"):
            _clean_dlg()
            st.rerun()


# ─── 月ナビゲーション ──────────────────────────────────────────
_today = date.today()
if "cal_year"  not in st.session_state:
    st.session_state.cal_year  = _today.year
if "cal_month" not in st.session_state:
    st.session_state.cal_month = _today.month

year  = st.session_state.cal_year
month = st.session_state.cal_month

nav1, nav2, nav3, nav4 = st.columns([1, 3, 1, 1])
with nav1:
    if st.button("◀ 前月", key="cal_prev"):
        m, y = month - 1, year
        if m < 1:
            m, y = 12, y - 1
        st.session_state.cal_year, st.session_state.cal_month = y, m
        st.rerun()
with nav3:
    if st.button("今月", key="cal_today_btn"):
        st.session_state.cal_year  = _today.year
        st.session_state.cal_month = _today.month
        st.rerun()
with nav4:
    if st.button("次月 ▶", key="cal_next"):
        m, y = month + 1, year
        if m > 12:
            m, y = 1, y + 1
        st.session_state.cal_year, st.session_state.cal_month = y, m
        st.rerun()
with nav2:
    st.markdown(f"### {year}年 {month}月")

# ─── カレンダー表示 ───────────────────────────────────────────
schedules = load_purchase_schedules()
entries_by_date = _build_entries(schedules, year, month)
st.markdown(_calendar_html(entries_by_date, year, month), unsafe_allow_html=True)

st.markdown("---")

# ─── 新規登録フォーム ─────────────────────────────────────────
st.subheader("📝 予定を登録する")

with st.form("sch_form", clear_on_submit=True):
    col1, col2 = st.columns(2)
    with col1:
        f_delivery = st.date_input("届く日 *", value=_today)
        f_farmer   = st.text_input("農家名")
        f_qty      = st.number_input("数量", value=1, min_value=1, step=1, format="%d")
    with col2:
        f_item     = st.text_input("品目 *")
        f_time_sel = st.selectbox("時間帯", TIME_OPTIONS, index=0)
        f_unit_sel = st.selectbox("単位",   UNIT_OPTIONS, index=UNIT_OPTIONS.index("箱"))
        f_unit_other = ""
        if f_unit_sel == "その他":
            f_unit_other = st.text_input("単位（自由入力）", placeholder="例：樽、コンテナ")

    f_memo = st.text_area("メモ（任意）", height=68)

    col3, col4 = st.columns(2)
    with col3:
        f_repeat     = st.selectbox("繰り返し", REPEAT_OPTIONS, index=0)
    with col4:
        f_repeat_end = st.date_input("繰り返し終了日（繰り返しの場合は必須）", value=None)

    f_exclude  = st.text_input("除外日（YYYY-MM-DD をカンマ区切り）",
                               placeholder="例：2026-12-25, 2027-01-01")
    submitted  = st.form_submit_button("💾 予定を登録する", use_container_width=True)

if submitted:
    if not f_item:
        st.error("品目は必須です。")
    elif f_repeat != "なし" and not f_repeat_end:
        st.error("繰り返しを設定する場合は「繰り返し終了日」が必須です。")
    else:
        time_val     = "" if f_time_sel == "指定なし" else f_time_sel
        unit_val     = f_unit_other.strip() if f_unit_sel == "その他" else f_unit_sel
        repeat_end_s = str(f_repeat_end) if (f_repeat != "なし" and f_repeat_end) else ""
        ok, err = save_purchase_schedule(
            item_name=f_item,
            delivery_date=str(f_delivery),
            time_range=time_val,
            farmer=f_farmer,
            quantity=int(f_qty),
            unit=unit_val,
            memo=f_memo,
            repeat=f_repeat,
            repeat_end=repeat_end_s,
            exclude_dates=f_exclude,
        )
        if ok:
            st.success("✅ 予定を登録しました！")
            load_purchase_schedules.clear()
            st.rerun()
        else:
            st.error(f"登録失敗: {err}")

st.markdown("---")

# ─── 表示中の月の予定一覧 ──────────────────────────────────────
st.subheader(f"📋 {year}年{month}月の予定一覧")

month_items: list[tuple[date, dict]] = []
for item in schedules:
    for d in _expand_to_month(item, year, month):
        month_items.append((d, item))
month_items.sort(key=lambda x: x[0])

if not month_items:
    st.caption("この月に予定はありません。")
else:
    delete_pending: str | None = st.session_state.get("sch_delete_pending")
    shown_confirm: set[str]    = set()

    for d, item in month_items:
        page_id   = item["page_id"]
        item_name = item.get("item_name", "")
        farmer    = item.get("farmer", "")
        time_range = item.get("time_range", "")
        qty    = item.get("quantity")
        unit   = item.get("unit", "")
        status = item.get("status", "予定")
        repeat = item.get("repeat") or "なし"
        memo   = item.get("memo", "")

        qty_disp = int(qty) if qty is not None and float(qty) == int(float(qty)) else qty
        qty_str  = f"{qty_disp}{unit}".strip() if qty is not None else unit

        label_parts = [str(d)]
        if time_range:
            label_parts.append(time_range)
        if farmer:
            label_parts.append(farmer)
        label_parts.append(item_name)
        if qty_str:
            label_parts.append(qty_str)
        if repeat != "なし":
            label_parts.append(f"（{repeat}）")

        status_icon = "✅" if status == "受取済み" else "📦"
        head = "　".join(label_parts)
        if memo:
            head += f"　📝{memo}"

        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([6, 1, 1, 1])
            c1.markdown(f"{status_icon} **{head}**")

            # ボタン列（単発のみ受取系ボタンを出す）
            if repeat == "なし":
                if status == "受取済み":
                    if c2.button("↩️", key=f"unrec_{page_id}_{d}", help="受取を取り消す"):
                        ok, err = mark_purchase_schedule_received(page_id, "予定")
                        if ok:
                            load_purchase_schedules.clear()
                            st.rerun()
                        else:
                            st.error(f"更新失敗: {err}")
                else:
                    if c2.button("✅", key=f"recv_{page_id}_{d}", help="受取済みにする"):
                        ok, err = mark_purchase_schedule_received(page_id)
                        if ok:
                            load_purchase_schedules.clear()
                            st.rerun()
                        else:
                            st.error(f"更新失敗: {err}")
            else:
                c2.empty()

            # 編集ボタン → ダイアログを開く
            if c3.button("✏️", key=f"edit_{page_id}_{d}", help="編集"):
                # 同じitemの古いダイアログ状態をクリアしてから開く
                for k in list(st.session_state.keys()):
                    if k.startswith("dlg_") and k.endswith(f"_{page_id}"):
                        st.session_state.pop(k, None)
                _show_edit_dialog(item)

            # 削除ボタン
            if c4.button("🗑️", key=f"del_{page_id}_{d}", help="削除"):
                st.session_state["sch_delete_pending"] = page_id
                st.rerun()

            if delete_pending == page_id and page_id not in shown_confirm:
                shown_confirm.add(page_id)
                if repeat != "なし":
                    st.warning("⚠️ 繰り返しの元予定全体が削除されます。よろしいですか？")
                else:
                    st.warning("⚠️ この予定を削除しますか？")
                conf_col, canc_col = st.columns([1, 1])
                if conf_col.button("削除する", key=f"confirm_del_{page_id}", type="primary"):
                    ok, err = delete_purchase_schedule_item(page_id)
                    if ok:
                        st.session_state.pop("sch_delete_pending", None)
                        load_purchase_schedules.clear()
                        st.rerun()
                    else:
                        st.error(f"削除失敗: {err}")
                if canc_col.button("キャンセル", key=f"cancel_del_{page_id}"):
                    st.session_state.pop("sch_delete_pending", None)
                    st.rerun()
