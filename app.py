import streamlit as st
import pandas as pd
from datetime import datetime, date, time

# =====================
# 基本設定
# =====================
st.set_page_config(page_title="シフト管理", layout="wide")
st.title("シフト管理（場所ごとに時間追加 / 実時間算出）")

today = date.today()

# =====================
# session_state 初期化
# =====================
if "roles" not in st.session_state:
    st.session_state.roles = ["オペ", "スポ"]

if "schedule" not in st.session_state:
    st.session_state.schedule = {
        "体育館": [],
        "7号館": [],
        "6号館": []
    }

if "tables" not in st.session_state:
    st.session_state.tables = {}

# =====================
# 役割管理（追加・削除）
# =====================
st.subheader("⚙️ 役割設定")

col1, col2 = st.columns([2, 1])

with col1:
    new_role = st.text_input("役割を追加")

with col2:
    if st.button("＋ 役割追加"):
        if new_role and new_role not in st.session_state.roles:
            st.session_state.roles.append(new_role)

st.caption("既存役割の削除")

for role in list(st.session_state.roles):
    c1, c2 = st.columns([4, 1])
    c1.write(role)
    if c2.button("削除", key=f"del_role_{role}"):
        st.session_state.roles.remove(role)

roles = ["（演目メモ）"] + st.session_state.roles

st.divider()

# =====================
# 色設定
# =====================
place_colors = {
    "体育館": "#A7C7E7",
    "7号館": "#C1E1C1",
    "6号館": "#F9D5A7"
}

# =====================
# ① 入力シート
# =====================
st.subheader("① 入力シート（場所ごとに時間を追加・削除）")

all_records = []

for place, blocks in st.session_state.schedule.items():
    st.markdown(f"## 📍 {place}")

    # ---- 時間追加UI ----
    c1, c2, c3 = st.columns([2, 2, 1])

    with c1:
        start = st.time_input(
            "開始",
            key=f"{place}_start",
            value=time(11, 0)
        )

    with c2:
        end = st.time_input(
            "終了",
            key=f"{place}_end",
            value=time(11, 40)
        )

    with c3:
        if st.button("＋ 時間追加", key=f"add_{place}"):
            label = f"{start.strftime('%H:%M')}-{end.strftime('%H:%M')}"
            if label not in [f"{b['start']}-{b['end']}" for b in blocks]:
                blocks.append({
                    "start": start.strftime("%H:%M"),
                    "end": end.strftime("%H:%M")
                })

    # ---- 時間削除UI ----
    if blocks:
        del_labels = [f"{b['start']}-{b['end']}" for b in blocks]
        del_target = st.selectbox(
            "削除する時間",
            del_labels,
            key=f"del_select_{place}"
        )

        if st.button("🗑 時間削除", key=f"del_time_{place}"):
            st.session_state.schedule[place] = [
                b for b in blocks
                if f"{b['start']}-{b['end']}" != del_target
            ]

    if not blocks:
        st.info("まだ時間が追加されていません")
        continue

    # ---- 表の準備 ----
    time_labels = [f"{b['start']}-{b['end']}" for b in blocks]
    table_key = f"table_{place}"

    if table_key not in st.session_state.tables:
        st.session_state.tables[table_key] = pd.DataFrame(
            "",
            index=roles,
            columns=time_labels
        )

    df = st.session_state.tables[table_key]

    # 行（役割）同期
    for r in roles:
        if r not in df.index:
            df.loc[r] = ""

    # 列（時間）同期
    for t in time_labels:
        if t not in df.columns:
            df[t] = ""

    # 並び順調整
    df = df.loc[roles, time_labels]
    st.session_state.tables[table_key] = df

    edited_df = st.data_editor(
        df,
        key=f"editor_{place}",
        use_container_width=True
    )

    # ---- 正規化 & 実時間算出 ----
    for block in blocks:
        start_dt = datetime.combine(
            today,
            datetime.strptime(block["start"], "%H:%M").time()
        )
        end_dt = datetime.combine(
            today,
            datetime.strptime(block["end"], "%H:%M").time()
        )
        minutes = int((end_dt - start_dt).total_seconds() / 60)

        label = f"{block['start']}-{block['end']}"

        for role in st.session_state.roles:
            person = edited_df.loc[role, label]
            if person != "":
                all_records.append({
                    "person": person,
                    "role": role,
                    "time": label,
                    "place": place,
                    "minutes": minutes
                })

data = pd.DataFrame(all_records)

# =====================
# ② 可視化（人 × 時間）
# =====================
st.subheader("② 可視化シート（人 × 時間）")

if data.empty:
    st.info("まだ入力がありません")
else:
    pivot = pd.pivot_table(
        data,
        index="time",
        columns="person",
        values="place",
        aggfunc="first"
    )

    def color_by_place(val):
        if pd.isna(val):
            return ""
        return f"background-color: {place_colors.get(val, '#EEEEEE')}"

    st.dataframe(
        pivot.style.applymap(color_by_place),
        use_container_width=True
    )

# =====================
# ③ 勤務時間集計（実時間）
# =====================
st.subheader("③ 勤務時間集計（実時間）")

if data.empty:
    st.info("まだ入力がありません")
else:
    summary = (
        data.groupby("person")["minutes"]
        .sum()
        .reset_index()
    )

    summary["時間"] = summary["minutes"] // 60
    summary["分"] = summary["minutes"] % 60
    summary = summary.drop(columns="minutes")

    st.dataframe(summary, use_container_width=True)
