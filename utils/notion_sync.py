import streamlit as st
from notion_client import Client
from datetime import datetime, timezone

DB_IDS = {
    "farm_diary":        "09ad62605aa543cfac7139c50b1e9b4c",
    "cultivation_plans": "4694b1ccdb5e415da4246adbcb6b3527",
    "recipes":           "7f6528a1c78a4e1cbe1fd11af1dadfc0",
    "chat_logs":         "fdd51460926141c2b2ce0b36adf474c2",
}

ACCOUNTING_PAGE_ID           = "388a73ede493800ea5fdd751647cba5d"
ACCOUNTING_DECISIONS_PAGE_ID = "644a9f42d1d74165bc1a1b75ab954766"
POP_PAGE_ID                  = "38ba73ede49380a5beb6e30548302f30"
HYGIENE_PAGE_ID              = "38ba73ede49380bbb4befb5d70db6726"
KENJIN_PAGE_ID               = "388a73ede4938018af0ddf46812b076d"

SOURCE_TYPE_LABEL = {
    "souhatsuchi": "🌸創発知",
    "kenjinchi":   "💙賢人知",
    "kasanatta":   "💜重なった知",
    "suuchi":      "🩶数値データ",
}


def _get_client():
    token = st.secrets.get("NOTION_TOKEN", "")
    if not token:
        return None
    return Client(auth=token)


def _select(value):
    return {"select": {"name": value}} if value else {"select": None}


def _rich_text(value):
    return {"rich_text": [{"text": {"content": str(value)[:2000]}}]} if value else {"rich_text": []}


def _title(value):
    return {"title": [{"text": {"content": str(value)[:2000]}}]}


def _date(value):
    return {"date": {"start": str(value)}} if value else {"date": None}


def save_farm_diary(date, weather, crop, work_done, observation, question, hypothesis, source_type, author=""):
    client = _get_client()
    if not client:
        return
    label = SOURCE_TYPE_LABEL.get(source_type, source_type)
    title_text = f"{date} / {crop}" if crop else str(date)

    # 「書いた人」「いいね数」プロパティが存在しない場合は自動追加
    _ensure_diary_properties(client)

    # 基本プロパティで保存を試みる。「書いた人」等でエラーが出た場合は
    # それらを除いて再試行する
    base_props = {
        "タイトル":     _title(title_text),
        "日付":         _date(date),
        "天候":         _select(weather),
        "作物":         _rich_text(crop),
        "作業内容":     _rich_text(work_done),
        "観察・気づき": _rich_text(observation),
        "疑問・問い":   _rich_text(question),
        "仮説":         _rich_text(hypothesis),
        "知識の種別":   _select(label),
    }
    extra_props = {
        "書いた人": _rich_text(author),
        "いいね数": {"number": 0},
    }
    try:
        client.pages.create(
            parent={"database_id": DB_IDS["farm_diary"]},
            properties={**base_props, **extra_props},
        )
    except Exception:
        # 追加プロパティが原因の場合は基本プロパティのみで再試行
        try:
            client.pages.create(
                parent={"database_id": DB_IDS["farm_diary"]},
                properties=base_props,
            )
        except Exception as e:
            st.warning(f"Notion同期エラー（農業日誌）: {e}")


def _ensure_diary_properties(client) -> None:
    """農業日誌DBに「書いた人」「いいね数」プロパティがなければ自動追加する。"""
    db_id = DB_IDS["farm_diary"]
    try:
        db = client.databases.retrieve(database_id=db_id)
        existing = db.get("properties", {})
        to_add = {}
        if "書いた人" not in existing:
            to_add["書いた人"] = {"rich_text": {}}
        if "いいね数" not in existing:
            to_add["いいね数"] = {"number": {}}
        if to_add:
            client.databases.update(database_id=db_id, properties=to_add)
    except Exception:
        pass  # プロパティ追加失敗は無視して保存を続行


def _ensure_likes_property(client) -> None:
    """後方互換のため残す。_ensure_diary_propertiesに委譲。"""
    _ensure_diary_properties(client)


def update_farm_diary_likes(page_id: str, current_likes: int) -> tuple[bool, str]:
    """農業日誌のいいね数を+1する。プロパティが存在しない場合は自動作成する。"""
    client = _get_client()
    if not client:
        return False, "Notionクライアント初期化失敗"
    try:
        client.pages.update(
            page_id=page_id,
            properties={"いいね数": {"number": current_likes + 1}},
        )
        return True, ""
    except Exception as e:
        err_str = str(e)
        # プロパティが存在しないエラーの場合はDBに追加してリトライ
        if "いいね数" in err_str or "property" in err_str.lower():
            _ensure_likes_property(client)
            try:
                client.pages.update(
                    page_id=page_id,
                    properties={"いいね数": {"number": current_likes + 1}},
                )
                return True, ""
            except Exception as e2:
                return False, str(e2)
        return False, err_str


def save_cultivation_plan(month, crop, sowing_date, planting_date, harvest_period,
                           companion_plants, required_materials, source_type):
    client = _get_client()
    if not client:
        return
    label = SOURCE_TYPE_LABEL.get(source_type, source_type)
    try:
        client.pages.create(
            parent={"database_id": DB_IDS["cultivation_plans"]},
            properties={
                "タイトル":           _title(f"{month} / {crop}"),
                "月":                _select(month),
                "作物":              _rich_text(crop),
                "播種時期":           _rich_text(sowing_date),
                "定植時期":           _rich_text(planting_date),
                "収穫時期":           _rich_text(harvest_period),
                "コンパニオンプランツ": _rich_text(companion_plants),
                "必要資材":           _rich_text(required_materials),
                "知識の種別":         _select(label),
            },
        )
    except Exception as e:
        st.warning(f"Notion同期エラー（栽培計画）: {e}")


def save_recipe(recipe_name, vegetable, ingredients, season, notes, source_type):
    client = _get_client()
    if not client:
        return
    label = SOURCE_TYPE_LABEL.get(source_type, source_type)
    try:
        client.pages.create(
            parent={"database_id": DB_IDS["recipes"]},
            properties={
                "料理名":                _title(recipe_name),
                "主な野菜":              _rich_text(vegetable),
                "材料・分量":            _rich_text(ingredients),
                "季節":                 _select(season),
                "メモ（保存法・原価・人気）": _rich_text(notes),
                "知識の種別":            _select(label),
            },
        )
    except Exception as e:
        st.warning(f"Notion同期エラー（料理）: {e}")


def _get_or_create_db(client, page_id: str, db_title: str) -> str | None:
    """ページの子DBを検索し、なければ作成してIDを返す。"""
    try:
        results = client.blocks.children.list(block_id=page_id)
        for block in results.get("results", []):
            if block.get("type") == "child_database":
                title = block.get("child_database", {}).get("title", "")
                if title == db_title:
                    return block["id"].replace("-", "")
        # DBが存在しないので作成
        db = client.databases.create(
            parent={"page_id": page_id},
            title=[{"text": {"content": db_title}}],
            properties={
                "質問": {"title": {}},
                "回答": {"rich_text": {}},
                "日時": {"date": {}},
            },
        )
        return db["id"].replace("-", "")
    except Exception as e:
        st.warning(f"Notion DB取得/作成エラー: {e}")
        return None


def save_accounting_log(question: str, answer: str):
    """会計ページの子DBに質問・回答を保存する。"""
    client = _get_client()
    if not client:
        return
    db_id = _get_or_create_db(client, ACCOUNTING_PAGE_ID, "会計チャットログ")
    if not db_id:
        return
    try:
        now = datetime.now(timezone.utc).isoformat()
        client.pages.create(
            parent={"database_id": db_id},
            properties={
                "質問": _title(question),
                "回答": _rich_text(answer),
                "日時": _date(now),
            },
        )
    except Exception as e:
        st.warning(f"Notion同期エラー（会計）: {e}")


# titleプロパティはNotionが「名前」として自動生成するため除外
# 「品物名」は既存titleプロパティ（「名前」）を流用する
_DECISIONS_PROPS_EXTRA = {
    "カテゴリ": {"select": {}},
    "量":       {"rich_text": {}},
    "金額":     {"rich_text": {}},
    "備考":     {"rich_text": {}},
    "日時":     {"date": {}},
}


DECISIONS_DB_ID = "38ea73ede4938132956fcdbed01c0f5f"


def save_accounting_decision(item_name: str, category: str, quantity: str, price: str, note: str, decision_date: str = "") -> bool:
    """会計決め事をDBに保存する。成功時True。decision_date は YYYY-MM-DD 形式（省略時は今日）。"""
    client = _get_client()
    if not client:
        return False
    try:
        date_val = decision_date if decision_date else datetime.now(timezone.utc).date().isoformat()
        client.pages.create(
            parent={"database_id": DECISIONS_DB_ID},
            properties={
                "品物名":   _title(item_name),
                "カテゴリ": _select(category),
                "量":       _rich_text(quantity),
                "金額":     _rich_text(price),
                "備考":     _rich_text(note),
                "日時":     _date(date_val),
            },
        )
        return True
    except Exception as e:
        st.warning(f"Notion同期エラー（会計決め事）: {e}")
        return False


def load_accounting_decisions() -> list[dict]:
    """会計決め事を全件取得して返す。"""
    client = _get_client()
    if not client:
        return []
    try:
        items = []
        cursor = None
        while True:
            params = {
                "database_id": DECISIONS_DB_ID,
                "page_size": 100,
                "sorts": [{"timestamp": "created_time", "direction": "descending"}],
            }
            if cursor:
                params["start_cursor"] = cursor
            res = client.databases.query(**params)
            for page in res.get("results", []):
                props = page.get("properties", {})
                name_val  = props.get("品物名", {}).get("title", [])
                cat_val   = props.get("カテゴリ", {})
                qty_val   = props.get("量", {}).get("rich_text", [])
                price_val = props.get("金額", {}).get("rich_text", [])
                note_val  = props.get("備考", {}).get("rich_text", [])
                item_name    = "".join(r.get("plain_text", "") for r in name_val)
                category     = (cat_val.get("select") or {}).get("name", "")
                quantity     = "".join(r.get("plain_text", "") for r in qty_val)
                price_text   = "".join(r.get("plain_text", "") for r in price_val)
                note_text    = "".join(r.get("plain_text", "") for r in note_val)
                if item_name or price_text:
                    items.append({
                        "page_id":   page["id"],
                        "item_name": item_name,
                        "category":  category,
                        "quantity":  quantity,
                        "price":     price_text,
                        "note":      note_text,
                    })
            if not res.get("has_more"):
                break
            cursor = res.get("next_cursor")
        return items
    except Exception as e:
        st.warning(f"Notion取得エラー（会計決め事）: {e}")
        return []


def update_accounting_decision(page_id: str, item_name: str, quantity: str, price: str, note: str) -> bool:
    """会計決め事の既存ページを上書き更新する。"""
    client = _get_client()
    if not client:
        return False
    try:
        client.pages.update(
            page_id=page_id,
            properties={
                "品物名": _title(item_name),
                "量":     _rich_text(quantity),
                "金額":   _rich_text(price),
                "備考":   _rich_text(note),
            },
        )
        return True
    except Exception as e:
        st.warning(f"Notion更新エラー（会計決め事）: {e}")
        return False


def update_purchase_record(
    page_id: str,
    purchase_date: str,
    supplier: str,
    product_name: str,
    unit_price: float,
    quantity: int,
    shipping: float,
    tax_type: str,
    total_unit_price: float,
    note: str,
) -> tuple[bool, str]:
    """仕入れ記録の既存ページを上書き更新する。"""
    client = _get_client()
    if not client:
        return False, "Notionクライアント初期化失敗"
    try:
        client.pages.update(
            page_id=page_id,
            properties={
                "商品名":       _title(product_name),
                "仕入日":       _date(purchase_date),
                "取引先":       _rich_text(supplier),
                "商品単価":     {"number": unit_price},
                "仕入個数":     {"number": quantity},
                "送料":         {"number": shipping},
                "消費税区分":   _select(tax_type),
                "商品単価合計": {"number": total_unit_price},
                "備考":         _rich_text(note),
            },
        )
        return True, ""
    except Exception as e:
        return False, str(e)


def delete_purchase_record(page_id: str) -> tuple[bool, str]:
    """仕入れ記録のページをアーカイブ（削除）する。"""
    client = _get_client()
    if not client:
        return False, "Notionクライアント初期化失敗"
    try:
        client.pages.update(page_id=page_id, archived=True)
        return True, ""
    except Exception as e:
        return False, str(e)


def _get_or_create_purchase_db(client) -> str | None:
    """会計ページに仕入れ記録DBを取得または作成してIDを返す。"""
    try:
        results = client.blocks.children.list(block_id=ACCOUNTING_PAGE_ID)
        for block in results.get("results", []):
            if block.get("type") == "child_database":
                if block.get("child_database", {}).get("title", "") == "仕入れ記録":
                    return block["id"].replace("-", "")
        db = client.databases.create(
            parent={"page_id": ACCOUNTING_PAGE_ID},
            title=[{"text": {"content": "仕入れ記録"}}],
            properties={
                "商品名":       {"title": {}},
                "仕入日":       {"date": {}},
                "取引先":       {"rich_text": {}},
                "商品単価":     {"number": {"format": "yen"}},
                "仕入個数":     {"number": {"format": "number"}},
                "送料":         {"number": {"format": "yen"}},
                "消費税区分":   {"select": {}},
                "商品単価合計": {"number": {"format": "yen"}},
                "備考":         {"rich_text": {}},
            },
        )
        return db["id"].replace("-", "")
    except Exception as e:
        st.warning(f"Notion DB取得/作成エラー（仕入れ記録）: {e}")
        return None


def save_purchase_record(
    purchase_date: str,
    supplier: str,
    product_name: str,
    unit_price: float,
    quantity: int,
    shipping: float,
    tax_type: str,
    total_unit_price: float,
    note: str,
) -> bool:
    """仕入れ記録DBに1商品分を保存する。成功時True。"""
    client = _get_client()
    if not client:
        return False, "Notionクライアント初期化失敗"
    db_id = "38ea73ede49381aaa109e3909bdead98"
    try:
        client.pages.create(
            parent={"database_id": db_id},
            properties={
                "商品名":       _title(product_name),
                "仕入日":       _date(purchase_date),
                "取引先":       _rich_text(supplier),
                "商品単価":     {"number": unit_price},
                "仕入個数":     {"number": quantity},
                "送料":         {"number": shipping},
                "消費税区分":   _select(tax_type),
                "商品単価合計": {"number": total_unit_price},
                "備考":         _rich_text(note),
            },
        )
        return True, ""
    except Exception as e:
        return False, str(e)


def load_purchase_records(limit: int = 20) -> list[dict]:
    """仕入れ記録DBから直近のレコードを取得して返す。"""
    client = _get_client()
    if not client:
        return []
    db_id = "38ea73ede49381aaa109e3909bdead98"
    try:
        res = client.databases.query(**{
            "database_id": db_id,
            "page_size": limit,
            "sorts": [{"timestamp": "created_time", "direction": "descending"}],
        })
        items = []
        for page in res.get("results", []):
            props = page.get("properties", {})
            def _txt(key):
                p = props.get(key, {})
                return "".join(r.get("plain_text", "") for r in p.get("rich_text", []))
            def _title(key):
                p = props.get(key, {})
                return "".join(r.get("plain_text", "") for r in p.get("title", []))
            def _num(key):
                return props.get(key, {}).get("number") or 0
            def _date(key):
                d = props.get(key, {}).get("date") or {}
                return d.get("start", "")
            items.append({
                "page_id":          page["id"],
                "purchase_date":    _date("仕入日"),
                "supplier":         _txt("取引先"),
                "product_name":     _title("商品名"),
                "unit_price":       _num("商品単価"),
                "total_unit_price": _num("商品単価合計"),
                "quantity":         _num("仕入個数"),
                "shipping":         _num("送料"),
                "tax_type":         (props.get("消費税区分", {}).get("select") or {}).get("name", "税込"),
                "note":             _txt("備考"),
            })
        return items
    except Exception as e:
        st.warning(f"Notion取得エラー（仕入れ記録）: {e}")
        return []


def save_pop_log(question: str, answer: str):
    """POPページの子DBに質問・回答を保存する。"""
    client = _get_client()
    if not client:
        return
    db_id = _get_or_create_db(client, POP_PAGE_ID, "POPチャットログ")
    if not db_id:
        return
    try:
        now = datetime.now(timezone.utc).isoformat()
        client.pages.create(
            parent={"database_id": db_id},
            properties={
                "質問": _title(question),
                "回答": _rich_text(answer),
                "日時": _date(now),
            },
        )
    except Exception as e:
        st.warning(f"Notion同期エラー（POP）: {e}")


def _get_or_create_expiry_db(client) -> str | None:
    """衛生ページに賞味期限管理DBを取得または作成してIDを返す。"""
    try:
        results = client.blocks.children.list(block_id=HYGIENE_PAGE_ID)
        for block in results.get("results", []):
            if block.get("type") == "child_database":
                title = block.get("child_database", {}).get("title", "")
                if title == "賞味期限管理":
                    return block["id"].replace("-", "")
        db = client.databases.create(
            parent={"page_id": HYGIENE_PAGE_ID},
            title=[{"text": {"content": "賞味期限管理"}}],
            properties={
                "商品名":   {"title": {}},
                "賞味期限": {"date": {}},
                "数量":     {"rich_text": {}},
                "保管場所": {"rich_text": {}},
                "備考":     {"rich_text": {}},
            },
        )
        return db["id"].replace("-", "")
    except Exception as e:
        st.warning(f"Notion DB取得/作成エラー（賞味期限）: {e}")
        return None


def save_expiry_item(product_name: str, expiry_date: str, quantity: str,
                     storage_location: str, note: str):
    """賞味期限管理DBに商品を保存する。"""
    client = _get_client()
    if not client:
        return False
    db_id = _get_or_create_expiry_db(client)
    if not db_id:
        return False
    try:
        client.pages.create(
            parent={"database_id": db_id},
            properties={
                "商品名":   _title(product_name),
                "賞味期限": _date(expiry_date),
                "数量":     _rich_text(quantity),
                "保管場所": _rich_text(storage_location),
                "備考":     _rich_text(note),
            },
        )
        return True
    except Exception as e:
        st.warning(f"Notion同期エラー（賞味期限）: {e}")
        return False


def load_expiry_items() -> list[dict]:
    """
    賞味期限管理DBの全レコードを取得して返す。
    返り値: [{"id": str, "product_name": str, "expiry_date": str,
               "quantity": str, "storage_location": str, "note": str}, ...]
    """
    client = _get_client()
    if not client:
        return []
    db_id = _get_or_create_expiry_db(client)
    if not db_id:
        return []
    try:
        results = client.databases.query(**{"database_id": db_id})
        items = []
        for page in results.get("results", []):
            props = page.get("properties", {})

            def _get_title(p):
                v = props.get(p, {}).get("title", [])
                return v[0]["text"]["content"] if v else ""

            def _get_text(p):
                v = props.get(p, {}).get("rich_text", [])
                return v[0]["text"]["content"] if v else ""

            def _get_date(p):
                v = props.get(p, {}).get("date")
                return v["start"] if v else ""

            items.append({
                "id":               page["id"],
                "product_name":     _get_title("商品名"),
                "expiry_date":      _get_date("賞味期限"),
                "quantity":         _get_text("数量"),
                "storage_location": _get_text("保管場所"),
                "note":             _get_text("備考"),
            })
        return items
    except Exception as e:
        st.warning(f"Notion読み込みエラー（賞味期限）: {e}")
        return []


def delete_expiry_item(page_id: str):
    """賞味期限管理DBのレコードをアーカイブ（削除）する。"""
    client = _get_client()
    if not client:
        return
    try:
        client.pages.update(page_id=page_id, archived=True)
    except Exception as e:
        st.warning(f"Notion削除エラー: {e}")


def load_chat_logs(limit: int = 30) -> list[dict]:
    """チャット記録DBから直近のログを取得して返す。"""
    client = _get_client()
    if not client:
        return []
    try:
        res = client.databases.query(**{
            "database_id": DB_IDS["chat_logs"],
            "page_size": limit,
            "sorts": [{"timestamp": "created_time", "direction": "descending"}],
        })
        items = []
        for page in res.get("results", []):
            props = page.get("properties", {})
            q_val = props.get("疑問・問い", {}).get("title", [])
            a_val = props.get("気づき・回答", {}).get("rich_text", [])
            t_val = props.get("関連トピック", {}).get("rich_text", [])
            s_val = props.get("知識の種別", {})
            question    = "".join(r.get("plain_text", "") for r in q_val)
            answer      = "".join(r.get("plain_text", "") for r in a_val)
            topics      = "".join(r.get("plain_text", "") for r in t_val)
            source_type = (s_val.get("select") or {}).get("name", "")
            if question:
                items.append({
                    "question":      question,
                    "answer":        answer,
                    "related_topics": topics,
                    "source_type":   source_type,
                })
        return items
    except Exception as e:
        st.warning(f"Notion取得エラー（チャットログ）: {e}")
        return []


def save_chat_log(question, answer, related_topics, source_type):
    client = _get_client()
    if not client:
        return
    label = SOURCE_TYPE_LABEL.get(source_type, source_type)
    try:
        client.pages.create(
            parent={"database_id": DB_IDS["chat_logs"]},
            properties={
                "疑問・問い":   _title(question),
                "気づき・回答": _rich_text(answer),
                "関連トピック": _rich_text(related_topics),
                "知識の種別":   _select(label),
            },
        )
    except Exception as e:
        st.warning(f"Notion同期エラー（チャット）: {e}")


# ── 料理チャットログDB ────────────────────────────────────
RECIPE_PAGE_ID_SYNC = "388a73ede4938076b4abd0b27c921982"  # 料理ページ
_recipe_chat_db_id: str | None = None  # 初回作成後にキャッシュ


def _get_or_create_recipe_chat_db(client) -> str:
    """料理ページ配下の「料理チャットログDB」を取得または作成する。"""
    global _recipe_chat_db_id
    if _recipe_chat_db_id:
        return _recipe_chat_db_id
    # 既存の子DBを検索
    try:
        blocks = client.blocks.children.list(block_id=RECIPE_PAGE_ID_SYNC, page_size=50)
        for b in blocks.get("results", []):
            if b.get("type") == "child_database":
                title = b.get("child_database", {}).get("title", "")
                if title == "料理チャットログDB":
                    _recipe_chat_db_id = b["id"]
                    return _recipe_chat_db_id
    except Exception:
        pass
    # なければ新規作成
    db = client.databases.create(
        parent={"type": "page_id", "page_id": RECIPE_PAGE_ID_SYNC},
        title=[{"type": "text", "text": {"content": "料理チャットログDB"}}],
        properties={
            "野菜":     {"title": {}},
            "質問種別": {"rich_text": {}},
            "回答":     {"rich_text": {}},
            "日時":     {"date": {}},
        },
    )
    _recipe_chat_db_id = db["id"]
    return _recipe_chat_db_id


def save_recipe_chat_log(vegetable: str, query_types: list, answer: str) -> None:
    """料理チャットログDBに質問・回答を保存する。"""
    client = _get_client()
    if not client:
        return
    try:
        db_id = _get_or_create_recipe_chat_db(client)
        client.pages.create(
            parent={"database_id": db_id},
            properties={
                "野菜":     _title(vegetable),
                "質問種別": _rich_text("、".join(query_types)),
                "回答":     _rich_text(answer[:2000]),
                "日時":     {"date": {"start": datetime.now(timezone.utc).date().isoformat()}},
            },
        )
    except Exception as e:
        st.warning(f"Notion同期エラー（料理チャットログ）: {e}")


@st.cache_data(ttl=60)
def load_recipe_chat_logs(limit: int = 20) -> list[dict]:
    """料理チャットログDBから直近のログを取得して返す。"""
    client = _get_client()
    if not client:
        return []
    try:
        db_id = _get_or_create_recipe_chat_db(client)
        res = client.databases.query(
            database_id=db_id,
            page_size=limit,
            sorts=[{"timestamp": "created_time", "direction": "descending"}],
        )
        items = []
        for page in res.get("results", []):
            props = page.get("properties", {})
            veg   = "".join(r.get("plain_text","") for r in props.get("野菜",{}).get("title",[]))
            qt    = "".join(r.get("plain_text","") for r in props.get("質問種別",{}).get("rich_text",[]))
            ans   = "".join(r.get("plain_text","") for r in props.get("回答",{}).get("rich_text",[]))
            date  = (props.get("日時",{}).get("date") or {}).get("start","")
            if veg or ans:
                items.append({"vegetable": veg, "query_types": qt, "answer": ans, "date": date})
        return items
    except Exception:
        return []


# ── POP記録DB ──────────────────────────────────────────────
POP_RECORD_DB_ID = "38ba73ede49380a5beb6e30548302f30"  # POPページ子DB（初回は動的に取得・作成）

def _get_or_create_pop_db(client) -> str:
    """POPページ配下の「POP記録DB」のDB IDを返す。なければ作成する。"""
    try:
        blocks = client.blocks.children.list(block_id=POP_PAGE_ID, page_size=100)
        for b in blocks.get("results", []):
            if b.get("type") == "child_database":
                title = b.get("child_database", {}).get("title", "")
                if title == "POP記録DB":
                    return b["id"].replace("-", "")
    except Exception:
        pass

    # 見つからなければ作成
    try:
        db = client.databases.create(
            parent={"type": "page_id", "page_id": POP_PAGE_ID},
            title=[{"type": "text", "text": {"content": "POP記録DB"}}],
            properties={
                "商品名": {"title": {}},
                "キーワード": {"rich_text": {}},
                "区分": {"select": {"options": [
                    {"name": "野菜",         "color": "green"},
                    {"name": "農家",         "color": "orange"},
                    {"name": "値札",         "color": "yellow"},
                    {"name": "イベント",     "color": "pink"},
                    {"name": "カフェメニュー", "color": "purple"},
                ]}},
                "登録日": {"date": {}},
            },
        )
        return db["id"].replace("-", "")
    except Exception as e:
        raise RuntimeError(f"POP記録DB作成失敗: {e}")


def _notion_upload_file(token: str, file_name: str, file_bytes: bytes, mime_type: str) -> str | None:
    """
    Notion File Upload API でファイルをアップロードし、file_upload_id を返す。
    失敗時は None を返す。
    """
    import requests

    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": "2022-06-28",
    }

    # 1. アップロードセッション作成
    try:
        res = requests.post(
            "https://api.notion.com/v1/file_uploads",
            headers=headers,
            json={},
            timeout=15,
        )
        if not res.ok:
            return None
        upload_id  = res.json()["id"]
        upload_url = res.json()["upload_url"]
    except Exception:
        return None

    # 2. ファイル送信
    try:
        res2 = requests.post(
            upload_url,
            headers={"Authorization": f"Bearer {token}", "Notion-Version": "2022-06-28"},
            files={"file": (file_name, file_bytes, mime_type)},
            timeout=60,
        )
        if not res2.ok:
            return None
    except Exception:
        return None

    return upload_id


def _find_pop_page_by_name(client, db_id: str, product_name: str) -> str | None:
    """商品名でPOP記録DBを検索し、既存ページIDを返す。なければNone。"""
    try:
        res = client.databases.query(
            database_id=db_id,
            filter={"property": "商品名", "title": {"equals": product_name}},
            page_size=1,
        )
        results = res.get("results", [])
        return results[0]["id"] if results else None
    except Exception:
        return None


def _delete_file_blocks(client, page_id: str):
    """ページ本文のファイルブロックをすべて削除する。"""
    try:
        blocks = client.blocks.children.list(block_id=page_id, page_size=100)
        for b in blocks.get("results", []):
            if b.get("type") == "file":
                try:
                    client.blocks.delete(block_id=b["id"])
                except Exception:
                    pass
    except Exception:
        pass


def save_pop_record(
    product_name: str,
    keyword: str,
    category: str,
    file_name: str,
    file_bytes: bytes | None,
    mime_type: str,
    drive_url: str = "",
) -> tuple[bool, str]:
    """
    POP記録DBにレコードを保存する。同名商品が存在する場合は上書き更新。
    - file_bytes が指定されている場合は Notion File Upload API でページに添付する。
    - drive_url が指定されている場合は外部リンクブロックをページ本文に追記する。
    返り値: (成功フラグ, エラーメッセージ)
    """
    import datetime as _dt

    token = st.secrets.get("NOTION_TOKEN", "")
    if not token:
        return False, "NOTION_TOKEN が設定されていません"

    client = _get_client()
    if not client:
        return False, "Notionクライアントの初期化に失敗しました"

    try:
        db_id = _get_or_create_pop_db(client)
    except RuntimeError as e:
        return False, str(e)

    today = _dt.date.today().isoformat()
    props = {
        "商品名":     _title(product_name),
        "キーワード": _rich_text(keyword),
        "区分":       _select(category),
        "登録日":     _date(today),
    }

    # 同名レコード検索：あれば上書き、なければ新規作成
    existing_id = _find_pop_page_by_name(client, db_id, product_name)
    try:
        if existing_id:
            client.pages.update(page_id=existing_id, properties=props)
            page_id = existing_id
            is_update = True
        else:
            page = client.pages.create(
                parent={"database_id": db_id},
                properties=props,
            )
            page_id = page["id"]
            is_update = False
    except Exception as e:
        return False, f"{'更新' if existing_id else '作成'}失敗: {e}"

    # 既存ファイル/リンクブロックを削除（上書き時）
    if is_update:
        _delete_file_blocks(client, page_id)

    # ファイルをNotionに添付
    if file_bytes:
        upload_id = _notion_upload_file(token, file_name, file_bytes, mime_type)
        if upload_id:
            try:
                client.blocks.children.append(
                    block_id=page_id,
                    children=[{
                        "type": "file",
                        "file": {
                            "type": "file_upload",
                            "file_upload": {"id": upload_id},
                        },
                    }],
                )
            except Exception:
                return True, "レコードは保存しましたが、Notionへのファイル添付に失敗しました"

    # GoogleドライブURLをページ本文にリンクブロックとして記録
    if drive_url:
        try:
            client.blocks.children.append(
                block_id=page_id,
                children=[{
                    "type": "bookmark",
                    "bookmark": {"url": drive_url},
                }],
            )
        except Exception:
            pass  # リンク追記失敗はサイレント（メタデータは保存済み）

    return True, "上書き更新しました" if is_update else ""


def load_pop_records(limit: int = 50) -> list[dict]:
    """
    POP記録DB から全件取得して返す。
    返り値: [{"page_id", "page_url", "product_name", "keyword", "category", "registered_date"}, ...]
    """
    client = _get_client()
    if not client:
        return []

    try:
        db_id = _get_or_create_pop_db(client)
    except Exception:
        return []

    try:
        res = client.databases.query(
            database_id=db_id,
            page_size=limit,
            sorts=[{"timestamp": "created_time", "direction": "descending"}],
        )
        items = []
        for page in res.get("results", []):
            props = page.get("properties", {})

            def _txt(key):
                return "".join(r.get("plain_text", "") for r in props.get(key, {}).get("rich_text", []))

            def _ttl(key):
                return "".join(r.get("plain_text", "") for r in props.get(key, {}).get("title", []))

            def _sel(key):
                return (props.get(key, {}).get("select") or {}).get("name", "")

            def _dt(key):
                d = props.get(key, {}).get("date")
                return d["start"] if d else ""

            items.append({
                "page_id":         page["id"],
                "page_url":        page.get("url", ""),
                "product_name":    _ttl("商品名"),
                "keyword":         _txt("キーワード"),
                "category":        _sel("区分"),
                "registered_date": _dt("登録日"),
            })
        return items
    except Exception:
        return []


# ── OAuth Token DB ─────────────────────────────────────────
def _get_or_create_oauth_db(client) -> str:
    """賢人コーナーページ配下の「OAuth Token DB」のDB IDを返す。なければ作成する。"""
    try:
        blocks = client.blocks.children.list(block_id=KENJIN_PAGE_ID, page_size=100)
        for b in blocks.get("results", []):
            if b.get("type") == "child_database":
                if b.get("child_database", {}).get("title", "") == "OAuth Token DB":
                    return b["id"].replace("-", "")
    except Exception:
        pass
    try:
        db = client.databases.create(
            parent={"type": "page_id", "page_id": KENJIN_PAGE_ID},
            title=[{"type": "text", "text": {"content": "OAuth Token DB"}}],
            properties={
                "service":       {"title": {}},
                "access_token":  {"rich_text": {}},
                "refresh_token": {"rich_text": {}},
                "expiry":        {"rich_text": {}},
            },
        )
        return db["id"].replace("-", "")
    except Exception as e:
        raise RuntimeError(f"OAuth Token DB作成失敗: {e}")


def save_oauth_token(service: str, access_token: str, refresh_token: str, expiry: str) -> bool:
    """
    OAuthトークンをNotion OAuth Token DBに保存（upsert）する。
    同じservice名のレコードが存在すれば更新、なければ新規作成。
    """
    client = _get_client()
    if not client:
        return False
    try:
        db_id = _get_or_create_oauth_db(client)
        # 既存レコード検索
        res = client.databases.query(
            database_id=db_id,
            filter={"property": "service", "title": {"equals": service}},
            page_size=1,
        )
        props = {
            "service":       _title(service),
            "access_token":  _rich_text(access_token[:2000]),
            "refresh_token": _rich_text(refresh_token or ""),
            "expiry":        _rich_text(expiry),
        }
        existing = res.get("results", [])
        if existing:
            client.pages.update(page_id=existing[0]["id"], properties=props)
        else:
            client.pages.create(parent={"database_id": db_id}, properties=props)
        return True
    except Exception:
        return False


# ── 仕入れ予定DB ─────────────────────────────────────────────
_purchase_schedule_db_id: str | None = None


def _get_or_create_purchase_schedule_db(client) -> str:
    """仕入れ予定DBのDB IDを返す。なければACCOUNTING_PAGE_IDの子として作成する。"""
    global _purchase_schedule_db_id
    if _purchase_schedule_db_id:
        return _purchase_schedule_db_id
    try:
        blocks = client.blocks.children.list(block_id=ACCOUNTING_PAGE_ID, page_size=100)
        for b in blocks.get("results", []):
            if b.get("type") == "child_database":
                if b.get("child_database", {}).get("title", "") == "仕入れ予定DB":
                    _purchase_schedule_db_id = b["id"].replace("-", "")
                    return _purchase_schedule_db_id
    except Exception:
        pass
    db = client.databases.create(
        parent={"type": "page_id", "page_id": ACCOUNTING_PAGE_ID},
        title=[{"type": "text", "text": {"content": "仕入れ予定DB"}}],
        properties={
            "品目":           {"title": {}},
            "届く日":         {"date": {}},
            "終了時刻":       {"rich_text": {}},
            "農家名":         {"rich_text": {}},
            "数量":           {"number": {}},
            "単位":           {"rich_text": {}},
            "メモ":           {"rich_text": {}},
            "状態":           {"select": {"options": [
                {"name": "予定",    "color": "blue"},
                {"name": "受取済み", "color": "green"},
            ]}},
            "繰り返し":       {"select": {"options": [
                {"name": "なし", "color": "default"},
                {"name": "毎週", "color": "yellow"},
                {"name": "隔週", "color": "orange"},
                {"name": "毎月", "color": "red"},
            ]}},
            "繰り返し終了日": {"date": {}},
            "除外日":         {"rich_text": {}},
        },
    )
    _purchase_schedule_db_id = db["id"].replace("-", "")
    return _purchase_schedule_db_id


def _ensure_purchase_schedule_properties(client, db_id: str) -> None:
    """仕入れ予定DBに必要なプロパティがなければ追加する。"""
    required = {
        "終了時刻":       {"rich_text": {}},
        "農家名":         {"rich_text": {}},
        "数量":           {"number": {}},
        "単位":           {"rich_text": {}},
        "メモ":           {"rich_text": {}},
        "状態":           {"select": {}},
        "繰り返し":       {"select": {}},
        "繰り返し終了日": {"date": {}},
        "除外日":         {"rich_text": {}},
    }
    try:
        db = client.databases.retrieve(database_id=db_id)
        existing = db.get("properties", {})
        to_add = {k: v for k, v in required.items() if k not in existing}
        if to_add:
            client.databases.update(database_id=db_id, properties=to_add)
    except Exception:
        pass


@st.cache_data(ttl=60)
def load_purchase_schedules() -> list[dict]:
    """仕入れ予定DBから全件取得して返す。"""
    client = _get_client()
    if not client:
        return []
    try:
        db_id = _get_or_create_purchase_schedule_db(client)
    except Exception:
        return []
    _ensure_purchase_schedule_properties(client, db_id)
    items = []
    cursor = None
    try:
        while True:
            params = {
                "database_id": db_id,
                "page_size": 100,
                "sorts": [{"property": "届く日", "direction": "ascending"}],
            }
            if cursor:
                params["start_cursor"] = cursor
            res = client.databases.query(**params)
            for page in res.get("results", []):
                props = page.get("properties", {})

                def _get_ttl(key, _p=props):
                    return "".join(r.get("plain_text", "") for r in _p.get(key, {}).get("title", []))

                def _get_txt(key, _p=props):
                    return "".join(r.get("plain_text", "") for r in _p.get(key, {}).get("rich_text", []))

                def _get_sel(key, _p=props):
                    return (_p.get(key, {}).get("select") or {}).get("name", "")

                def _get_dt(key, _p=props):
                    d = _p.get(key, {}).get("date")
                    return d["start"] if d else ""

                def _get_num(key, _p=props):
                    return _p.get(key, {}).get("number")

                items.append({
                    "page_id":       page["id"],
                    "item_name":     _get_ttl("品目"),
                    "delivery_date": _get_dt("届く日"),
                    "time_range":    _get_txt("終了時刻"),
                    "farmer":        _get_txt("農家名"),
                    "quantity":      _get_num("数量"),
                    "unit":          _get_txt("単位"),
                    "memo":          _get_txt("メモ"),
                    "status":        _get_sel("状態") or "予定",
                    "repeat":        _get_sel("繰り返し") or "なし",
                    "repeat_end":    _get_dt("繰り返し終了日"),
                    "exclude_dates": _get_txt("除外日"),
                })
            if not res.get("has_more"):
                break
            cursor = res.get("next_cursor")
    except Exception:
        pass
    return items


def save_purchase_schedule(
    item_name: str,
    delivery_date: str,
    time_range: str,
    farmer: str,
    quantity,
    unit: str,
    memo: str,
    repeat: str,
    repeat_end: str,
    exclude_dates: str,
) -> tuple[bool, str]:
    """仕入れ予定DBに1件保存する。成功時 (True, "")、失敗時 (False, エラー文字列)。"""
    client = _get_client()
    if not client:
        return False, "Notionクライアント初期化失敗"
    try:
        db_id = _get_or_create_purchase_schedule_db(client)
    except RuntimeError as e:
        return False, str(e)
    _ensure_purchase_schedule_properties(client, db_id)
    props = {
        "品目":    _title(item_name),
        "届く日":  _date(delivery_date),
        "終了時刻": _rich_text(time_range),
        "農家名":  _rich_text(farmer),
        "単位":    _rich_text(unit),
        "メモ":    _rich_text(memo),
        "状態":    _select("予定"),
        "繰り返し": _select(repeat or "なし"),
        "除外日":  _rich_text(exclude_dates),
    }
    if quantity is not None:
        props["数量"] = {"number": int(quantity)}
    if repeat and repeat != "なし" and repeat_end:
        props["繰り返し終了日"] = _date(repeat_end)
    try:
        client.pages.create(parent={"database_id": db_id}, properties=props)
        return True, ""
    except Exception as e:
        return False, str(e)


def update_purchase_schedule_item(
    page_id: str,
    item_name: str,
    delivery_date: str,
    time_range: str,
    farmer: str,
    quantity,
    unit: str,
    memo: str,
    repeat: str,
    repeat_end: str,
    exclude_dates: str,
) -> tuple[bool, str]:
    """仕入れ予定の既存ページを上書き更新する。"""
    client = _get_client()
    if not client:
        return False, "Notionクライアント初期化失敗"
    props = {
        "品目":    _title(item_name),
        "届く日":  _date(delivery_date),
        "終了時刻": _rich_text(time_range),
        "農家名":  _rich_text(farmer),
        "単位":    _rich_text(unit),
        "メモ":    _rich_text(memo),
        "繰り返し": _select(repeat or "なし"),
        "除外日":  _rich_text(exclude_dates),
    }
    if quantity is not None:
        props["数量"] = {"number": int(quantity)}
    else:
        props["数量"] = {"number": None}
    if repeat and repeat != "なし" and repeat_end:
        props["繰り返し終了日"] = _date(repeat_end)
    else:
        props["繰り返し終了日"] = {"date": None}
    try:
        client.pages.update(page_id=page_id, properties=props)
        return True, ""
    except Exception as e:
        return False, str(e)


def delete_purchase_schedule_item(page_id: str) -> tuple[bool, str]:
    """仕入れ予定のページをアーカイブ（削除）する。"""
    client = _get_client()
    if not client:
        return False, "Notionクライアント初期化失敗"
    try:
        client.pages.update(page_id=page_id, archived=True)
        return True, ""
    except Exception as e:
        return False, str(e)


def mark_purchase_schedule_received(page_id: str, status: str = "受取済み") -> tuple[bool, str]:
    """仕入れ予定の状態を更新する。デフォルトは「受取済み」。「予定」を渡すと取り消せる。"""
    client = _get_client()
    if not client:
        return False, "Notionクライアント初期化失敗"
    try:
        client.pages.update(
            page_id=page_id,
            properties={"状態": _select(status)},
        )
        return True, ""
    except Exception as e:
        return False, str(e)


def purchase_schedule_to_rrule(repeat: str, repeat_end: str, exclude_dates: str) -> str:
    """繰り返し設定をRRULE文字列に変換する（Googleカレンダー連携用。現在は呼び出さない）。"""
    freq_map = {"毎週": "WEEKLY", "隔週": "WEEKLY;INTERVAL=2", "毎月": "MONTHLY"}
    freq = freq_map.get(repeat, "")
    if not freq:
        return ""
    rrule = f"RRULE:FREQ={freq}"
    if repeat_end:
        rrule += f";UNTIL={repeat_end.replace('-', '')}"
    exdates = [d.strip().replace("-", "") for d in (exclude_dates or "").split(",") if d.strip()]
    if exdates:
        rrule += "\nEXDATE:" + ",".join(exdates)
    return rrule


def load_oauth_token(service: str) -> dict | None:
    """
    Notion OAuth Token DB から指定サービスのトークンを読み込む。
    返り値: {"access_token", "refresh_token", "expiry"} or None
    """
    client = _get_client()
    if not client:
        return None
    try:
        db_id = _get_or_create_oauth_db(client)
        res = client.databases.query(
            database_id=db_id,
            filter={"property": "service", "title": {"equals": service}},
            page_size=1,
        )
        results = res.get("results", [])
        if not results:
            return None
        props = results[0].get("properties", {})
        def _txt(key):
            return "".join(r.get("plain_text", "") for r in props.get(key, {}).get("rich_text", []))
        return {
            "access_token":  _txt("access_token"),
            "refresh_token": _txt("refresh_token"),
            "expiry":        _txt("expiry"),
        }
    except Exception:
        return None
