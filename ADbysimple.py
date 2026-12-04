# -*- coding: utf-8 -*-
"""
广告TACOS预算模拟（简易版）
- 运营自行上传Excel读取数据，无需登录、无需远程数据源
- 顶部保留【店铺整体概况】单月快照卡片（无环比，基于上传数据直接汇总）
- 核心模块：自定义TACOS预算模拟
- 规则变更：不区分新老品，不扣新品刚性广告费；
  全店允许总广告花费 = 全店总销售额 × 全局目标TACOS，
  再按各SKU历史实际广告花费占比直接分配该预算池
"""

import streamlit as st
import pandas as pd
import numpy as np
import json

# ===================== 页面基础配置 =====================
st.set_page_config(
    page_title="广告TACOS预算模拟（简易版）",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.title("📈 广告TACOS预算模拟（简易版）")

# ===================== 列名兼容匹配 =====================
def pick_col(df, candidates, default=None):
    """按候选列名顺序匹配，找到即返回，否则返回default"""
    for c in candidates:
        if c in df.columns:
            return c
    return default

COL_ALIASES = {
    "msku":      ["MSKU", "msku", "MSKU编码", "SKU", "sku"],
    "name":      ["品名", "商品名", "标题", "名称"],
    "sales":     ["销售额", "全店销售额", "总销售额"],
    "ad_sales":  ["广告销售额"],
    "ad_spend":  ["广告花费", "广告费", "广告支出"],
    "ad_order":  ["广告订单量", "广告订单数"],
    "order":     ["订单量", "总订单量", "订单数"],
    "imp":       ["展示", "曝光量", "展现量"],
    "click":     ["点击", "点击量"],
}

# ===================== 文件上传 =====================
uploaded_file = st.file_uploader(
    "📂 上传广告数据Excel（.xlsx / .xls）",
    type=["xlsx", "xls"],
    help="文件需包含：销售额、广告花费、广告销售额；广告订单量/订单量/展示/点击/MSKU/品名缺失时按0或空处理"
)

if uploaded_file is None:
    st.info("👆 请先上传广告数据文件，上传后自动生成概况与模拟表格。")
    st.stop()

# ✅ 调试：能走到这里，说明文件已经传到后端了
st.write("✅ 已收到文件：", uploaded_file.name, f"大小：{uploaded_file.size} 字节")

# ---------- 读取Excel ----------
try:
    xl = pd.ExcelFile(uploaded_file)
    st.write("📋 识别到工作表：", xl.sheet_names)

    # 优先读取“源数据”表，没有则读第一张表
    sheet_name = "源数据" if "源数据" in xl.sheet_names else xl.sheet_names[0]
    st.write("📖 准备读取工作表：", sheet_name)

    df_raw = pd.read_excel(uploaded_file, sheet_name=sheet_name)
    st.write("✅ 读取成功，行数：", len(df_raw), "列数：", len(df_raw.columns))
    st.write("📌 实际列名：", list(df_raw.columns))

except Exception as e:
    st.error(f"❌ 文件读取失败：{e}")
    st.stop()

# ---------- 列名映射 ----------
col_msku     = pick_col(df_raw, COL_ALIASES["msku"])
col_name     = pick_col(df_raw, COL_ALIASES["name"])
col_sales    = pick_col(df_raw, COL_ALIASES["sales"])
col_ad_sales = pick_col(df_raw, COL_ALIASES["ad_sales"])
col_ad_spend = pick_col(df_raw, COL_ALIASES["ad_spend"])
col_ad_order = pick_col(df_raw, COL_ALIASES["ad_order"])
col_order    = pick_col(df_raw, COL_ALIASES["order"])
col_imp      = pick_col(df_raw, COL_ALIASES["imp"])
col_click    = pick_col(df_raw, COL_ALIASES["click"])

# ---------- 核心列校验 ----------
missing = []
if col_sales is None:    missing.append("销售额")
if col_ad_spend is None: missing.append("广告花费")
if col_ad_sales is None: missing.append("广告销售额")
if missing:
    st.error(f"❌ 上传文件缺少核心列：{ '、'.join(missing) }，请检查表头后重新上传！")
    st.stop()


# ---------- 数值清洗 ----------
def to_num(series):
    return pd.to_numeric(series, errors="coerce").fillna(0)

df_raw[col_sales] = to_num(df_raw[col_sales])
df_raw[col_ad_spend] = to_num(df_raw[col_ad_spend])
df_raw[col_ad_sales] = to_num(df_raw[col_ad_sales])
for c in [col_ad_order, col_order, col_imp, col_click]:
    if c is not None:
        df_raw[c] = to_num(df_raw[c])

# ===================== 一、店铺整体概况（上传数据直接汇总，无环比） =====================
st.markdown("## 🎯 一、店铺整体概况（上传数据汇总）")

ad_spend_total = df_raw[col_ad_spend].sum()
sales_total = df_raw[col_sales].sum()
ad_sales_total = df_raw[col_ad_sales].sum()
ad_order_total = df_raw[col_ad_order].sum() if col_ad_order else 0
all_order_total = df_raw[col_order].sum() if col_order else 0
imp_total = df_raw[col_imp].sum() if col_imp else 0
click_total = df_raw[col_click].sum() if col_click else 0

# 衍生指标（除0兜底）
tacos = ad_spend_total / sales_total if sales_total else 0
acos = ad_spend_total / ad_sales_total if ad_sales_total else 0
roas = ad_sales_total / ad_spend_total if ad_spend_total else 0
asoas = ad_sales_total / sales_total if sales_total else 0
cpc = ad_spend_total / click_total if click_total else 0
ctr = click_total / imp_total if imp_total else 0
cvr = ad_order_total / click_total if click_total else 0

# 第一行：5卡
r1c1, r1c2, r1c3, r1c4, r1c5 = st.columns(5)
with r1c1:
    st.metric("总广告花费", f"${ad_spend_total:,.2f}")
with r1c2:
    st.metric("全店总销售额", f"${sales_total:,.2f}")
with r1c3:
    st.metric("广告销售额", f"${ad_sales_total:,.2f}")
with r1c4:
    st.metric("广告订单总数", f"{ad_order_total:,.0f}")
with r1c5:
    st.metric("全店总订单", f"{all_order_total:,.0f}")

# 第二行：4卡
r2c1, r2c2, r2c3, r2c4 = st.columns(4)
with r2c1:
    st.metric("TACOS 广告花费占比", f"{tacos:.2%}")
with r2c2:
    st.metric("ACOS 广告销售成本", f"{acos:.2%}")
with r2c3:
    st.metric("ROAS 投产比", f"{roas:.2f}")
with r2c4:
    st.metric("ASoAS 广告销售依赖度", f"{asoas:.2%}")

# 第三行：3卡
r3c1, r3c2, r3c3 = st.columns(3)
with r3c1:
    st.metric("CPC 单次点击成本", f"${cpc:.2f}")
with r3c2:
    st.metric("CTR 点击率", f"{ctr:.2%}")
with r3c3:
    st.metric("CVR 广告转化率", f"{cvr:.2%}")

st.info(f"""
【概况说明】
1. 广告投放总额 ${ad_spend_total:,.2f}，广告成交销售额 ${ad_sales_total:,.2f}，全店总销售额 ${sales_total:,.2f}，TACOS {tacos:.2%}
2. 广告自身转化成本 ACOS {acos:.2%}，每投入1美金广告带来 {roas:.2f} 美金广告营收
3. 店铺 {asoas:.2%} 的营收来自付费广告，剩余为自然免费流量订单
4. CPC ${cpc:.2f}，CTR {ctr:.2%}，CVR {cvr:.2%}
""")

st.divider()

# ===================== 二、自定义TACOS预算模拟 =====================
st.markdown("## 📈 二、自定义TACOS预算模拟")

# ---------- 模拟用数据集：仅保留销售额>0的SKU ----------
df_sim = df_raw[df_raw[col_sales] > 0].copy()
if df_sim.empty:
    st.warning("⚠️ 上传数据中没有销售额>0的SKU，无法进行预算模拟。")
    st.stop()

# 构造展示用列（缺失列补空，避免报错）
df_sim["MSKU"] = df_sim[col_msku].astype(str) if col_msku else ""
df_sim["品名"] = df_sim[col_name].astype(str) if col_name else ""
df_sim["销售额"] = df_sim[col_sales]
df_sim["广告花费"] = df_sim[col_ad_spend]
df_sim["广告销售额"] = df_sim[col_ad_sales]
df_sim["单品当前TACOS"] = df_sim.apply(
    lambda r: round(r["广告花费"] / r["销售额"] * 100, 2) if r["销售额"] > 0 else 0, axis=1
)

# ---------- session状态 ----------
if "sim_df_result" not in st.session_state:
    st.session_state.sim_df_result = None
if "sim_summary" not in st.session_state:
    st.session_state.sim_summary = None
if "html_json_rows" not in st.session_state:
    st.session_state.html_json_rows = None
if "html_global_t" not in st.session_state:
    st.session_state.html_global_t = None

# ---------- 模拟规则说明 ----------
st.markdown("""
> 📘**模拟规则（销售额固定，不区分新老品，不扣新品刚性广告费）**
> 1. **全店允许总广告花费 = 全店总销售额 × 全局目标TACOS**
> 2. 预算池 = 全店允许总广告花费（不再扣除新品刚性广告费）
> 3. **基准分配规则：按各SKU历史实际广告花费占全部实际广告花费的比例分配预算池**
>    - 单品基准广告花费 = 预算池 ×（单品实际广告花费 ÷ 全部SKU实际广告花费）
>    - 单品基准TACOS = 单品基准广告花费 ÷ SKU销售额 × 100，每个SKU基准TACOS各不相同
>    - 兜底：若全部SKU历史实际广告花费均为0，则预算池按SKU数量平均分摊
> 4. 修改后广告花费 = SKU销售额 × 手动输入的修改TACOS
> 5. 花费差值 = 修改后广告花费 − 基准广告花费（多花为正）
> 💡 微小±0.01属于计算机浮点精度误差。
""")

# ---------- 全局目标TACOS输入 ----------
col1, col2 = st.columns([4, 1])
with col1:
    global_t = st.number_input(
        "全局目标TACOS(%)", min_value=0.0, max_value=50.0,
        value=15.0, step=0.5,
        help="全店允许总广告花费 = 全店总销售额 × 该目标TACOS；基准预算按历史实际广告花费占比分配"
    )
with col2:
    reset_sim = st.button("🔄 重置模拟", type="secondary")
    if reset_sim:
        st.session_state.html_json_rows = None
        st.session_state.html_global_t = None
        st.session_state.sim_df_result = None
        st.session_state.sim_summary = None
        st.rerun()

start_calc = st.button("✅ 确认参数，生成模拟表格", type="primary")

if start_calc:
    df_html = df_sim.copy()
    json_rows = df_html[["MSKU", "品名", "销售额", "单品当前TACOS", "广告花费"]].to_json(
        orient="records", force_ascii=False
    )
    st.session_state.html_json_rows = json_rows
    st.session_state.html_global_t = str(global_t)

# ---------- HTML前端实时计算表格 ----------
if st.session_state.html_json_rows is not None:
    json_rows = st.session_state.html_json_rows
    gt_val = st.session_state.html_global_t

    html_tpl = '''
    <div style="font-size:13px;">
    <div style="display:flex;gap:15px;flex-wrap:wrap;margin-bottom:15px;padding:10px;background:#f6f8fa;border-radius:6px;">
      <div><b>当前选定全局TACOS：</b><span id="sumT" style="color:#165DFF;font-weight:bold;">__GT__%</span></div>
      <div><b>全店总销售额：</b>$<span id="sumSales" style="color:#165DFF;font-weight:bold;">0</span></div>
      <div><b>全店允许总广告花费：</b>$<span id="sumTotalAllow" style="color:#00B42A;font-weight:bold;">0</span></div>
      <div><b>基准总花费：</b>$<span id="baseTotal" style="color:#722ED1;font-weight:bold;">0</span></div>
      <div><b>修改后模拟总花费：</b>$<span id="editTotalSpend" style="color:#722ED1;font-weight:bold;">0</span></div>
      <div><b>修改后整体TACOS：</b><span id="editWholeTacos" style="color:#F53F3F;font-weight:bold;">0%</span></div>
    </div>
    <div style="max-height:400px;overflow:auto;">
    <table border="1" cellpadding="4" cellspacing="0" style="width:100%;border-collapse:collapse;">
    <thead>
    <tr style="background:#e5e6eb;">
    <th>MSKU</th><th>品名</th><th>销售额</th>
    <th>当前实际TACOS(%)</th><th>当前实际广告花费</th>
    <th>单品基准TACOS(%)<br />【基准只读】</th>
    <th>基准广告花费<br />【基准只读】</th>
    <th>修改的TACOS(%)<br />【可编辑】</th>
    <th>修改TACOS的广告花费</th>
    <th>花费差值(修改-基准)<br />【多花为正】</th>
    </tr>
    </thead>
    <tbody id="tb"></tbody>
    </table>
    </div>
    <br />
    <button onclick="saveData()" style="background:#165DFF;color:white;padding:6px 14px;border-radius:4px;border:none;">✅ 回传结果到看板（一键复制JSON）</button>
    <div id="tip" style="color:#00875a;display:none;margin:8px 0;">✅JSON已复制到剪贴板！粘贴到下方输入框，点击解析按钮即可</div>
    </div>
    <script>
    const rows = JSON.parse(`__ROWS__`);
    const gT = Number("__GT__");
    const totalSales = rows.reduce((s,r)=>s+Number(r["销售额"]),0);
    const tb = document.getElementById("tb");

    // ===== 不区分新老品：全店允许总广告花费直接作为预算池 =====
    const totalAllow = totalSales * gT / 100;

    // ===== 按历史实际广告花费占比分配预算池 =====
    const sumRealSpend = rows.reduce((s, r)=> s + Number(r["广告花费"]), 0);

    rows.forEach(r=>{
      const sales = Number(r["销售额"]);
      const realSpend = Number(r["广告花费"]);
      let baseSpend;
      if(sumRealSpend > 0){
        // 基准花费 = 预算池 ×（单品实际花费 / 全部实际花费）
        baseSpend = totalAllow * (realSpend / sumRealSpend);
      }else{
        // 全部SKU历史花费均为0：预算池平均分摊
        baseSpend = totalAllow / rows.length;
      }
      // 反算单品基准TACOS（每个SKU各自独立）
      const baseTacos = sales > 0 ? (baseSpend / sales) * 100 : 0;

      r.baseTacos = baseTacos;
      r.baseSpend = baseSpend;
      r.editTacos = baseTacos;
      r.editSpend = baseSpend;
    });

    function recalc(){
      tb.innerHTML = "";
      let sumEditTotal = 0;
      let sumBase = 0;
      rows.forEach((row,idx)=>{
        const tr = document.createElement("tr");
        const sales = Number(row["销售额"]);
        const curAd = Number(row["广告花费"]);
        const curTacos = Number(row["单品当前TACOS"]);
        let baseTacos = row.baseTacos;
        let baseSpend = row.baseSpend;
        let editTacos = Number(row.editTacos);
        let editSpend = 0;
        let diff = 0;

        editSpend = sales * editTacos / 100;
        diff = editSpend - baseSpend;

        editSpend = Math.round(editSpend * 100) / 100;
        baseSpend = Math.round(baseSpend * 100) / 100;
        diff = Math.round(diff * 100) / 100;

        row.editSpend = editSpend;
        sumEditTotal += editSpend;
        sumBase += baseSpend;

        let diffColor = "#000000";
        if(diff > 1) diffColor = "#c41e3a";
        if(diff < -1) diffColor = "#00875a";

        tr.innerHTML = `
    <td>${row.MSKU||""}</td>
    <td>${(row.品名||"").replace(/[<>]/g,"")}</td>
    <td>$${sales.toFixed(2)}</td>
    <td>${curTacos.toFixed(2)}%</td>
    <td>$${curAd.toFixed(2)}</td>
    <td>${baseTacos.toFixed(2)}%</td>
    <td>$${baseSpend.toFixed(2)}</td>
    <td><input type="number" min=0 max=50 step=0.5 style="width:70px" value="${editTacos.toFixed(2)}" onchange="updateTacos(${idx},this.value)"></td>
    <td>$${editSpend.toFixed(2)}</td>
    <td style="color:${diffColor};font-weight:bold">${diff.toFixed(2)}</td>
    `;
        tb.appendChild(tr);
      });

      let editWholeTacos = totalSales > 0 ? (sumEditTotal / totalSales * 100) : 0;
      document.getElementById("sumSales").innerText = totalSales.toFixed(2);
      document.getElementById("sumTotalAllow").innerText = totalAllow.toFixed(2);
      document.getElementById("baseTotal").innerText = sumBase.toFixed(2);
      document.getElementById("editTotalSpend").innerText = sumEditTotal.toFixed(2);
      document.getElementById("editWholeTacos").innerText = editWholeTacos.toFixed(2) + "%";
    }

    function updateTacos(idx,val){
      rows[idx].editTacos = Number(val);
      recalc();
    }

    function roundObj2(obj) {
      const newObj = {...obj};
      for(let k in newObj) {
        const v = newObj[k];
        if(typeof v === 'number'){
          newObj[k] = Math.round(v * 100) / 100;
        }
      }
      return newObj;
    }

    async function saveData(){
      const payloadRaw = {
        global_t: gT,
        total_sales: totalSales,
        rows: rows.map(roundObj2)
      };
      const payload = JSON.stringify(payloadRaw);
      await navigator.clipboard.writeText(payload);
      document.getElementById("tip").style.display = "block";
      setTimeout(()=>{document.getElementById("tip").style.display="none"},3000)
    }

    recalc();
    </script>
    '''

    html_code = html_tpl.replace("__GT__", gt_val).replace("__ROWS__", json_rows)
    st.components.v1.html(html_code, height=600, scrolling=True)

    # ---------- JSON回传解析 ----------
    st.info("👉调整完单品TACOS，点击【回传结果到看板（一键复制JSON）】，粘贴到下方输入框，再点【解析回传结果】")
    json_input = st.text_area("粘贴回传JSON", height=120)
    parse_btn = st.button("📥 解析回传结果", type="primary")

    if parse_btn:
        try:
            payload = json.loads(json_input.strip())
            df_res = pd.DataFrame(payload["rows"])

            # 直接复用JS已算好的值，禁止二次重算
            df_res["base_spend"] = df_res["baseSpend"]
            df_res["base_tacos"] = df_res["baseTacos"]
            df_res["edit_tacos"] = df_res["editTacos"]
            df_res["edit_spend"] = df_res["editSpend"]
            df_res["diff_spend"] = (df_res["edit_spend"] - df_res["base_spend"]).round(2)

            numeric_cols = df_res.select_dtypes(include=["float", "int"]).columns
            df_res[numeric_cols] = df_res[numeric_cols].round(2)

            st.session_state.sim_df_result = df_res
            st.session_state.sim_summary = {
                "global_t": payload["global_t"],
                "total_sales": payload["total_sales"]
            }
            st.success("✅解析成功！上方编辑表格保留，下方展示模拟结果，可继续修改TACOS重新测算")
            st.rerun()
        except Exception as e:
            st.error(f"解析失败：{e}")

    # ---------- 模拟结果展示 ----------
    if st.session_state.sim_df_result is not None:
        st.divider()
        st.subheader("📊 本次TACOS模拟回传结果")
        sm = st.session_state.sim_summary
        df_res = st.session_state.sim_df_result.copy()

        total_sales = sm["total_sales"]
        base_global_t = sm["global_t"]
        base_total_budget = total_sales * base_global_t / 100

        sum_edit_spend = df_res["edit_spend"].sum()
        sim_total_budget = sum_edit_spend
        sim_global_tacos = sim_total_budget / total_sales * 100 if total_sales > 0 else 0

        st.markdown("##### 基准参数")
        bc1, bc2, bc3, bc4 = st.columns(4)
        with bc1:
            st.metric("全局目标TACOS", f"{base_global_t}%")
        with bc2:
            st.metric("全店总销售额", f"${total_sales:,.2f}")
        with bc3:
            st.metric("全店允许总预算广告花费", f"${base_total_budget:,.2f}")
        with bc4:
            st.metric("基准总花费", f"${df_res['base_spend'].sum():,.2f}")

        st.markdown("##### 模拟后参数")
        sc1, sc2, sc3, sc4 = st.columns(4)
        with sc1:
            st.metric("模拟后整体TACOS", f"{sim_global_tacos:.2f}%")
        with sc2:
            st.metric("全店总销售额", f"${total_sales:,.2f}")
        with sc3:
            st.metric("模拟后总广告花费", f"${sim_total_budget:,.2f}",
                      delta=f"{sim_total_budget - base_total_budget:.2f}")
        with sc4:
            st.metric("相对基准总花费", f"${df_res['edit_spend'].sum():,.2f}",
                      delta=f"{df_res['edit_spend'].sum() - df_res['base_spend'].sum():.2f}")

        # ---------- 明细表 ----------
        df_show = st.session_state.sim_df_result.copy()
        df_show = df_show.rename(columns={
            "单品当前TACOS": "当前实际TACOS(%)",
            "base_tacos": "单品基准TACOS(%)【基准只读】",
            "base_spend": "基准广告花费【基准只读】",
            "edit_tacos": "修改的TACOS(%)【可编辑】",
            "edit_spend": "修改TACOS的广告花费",
            "diff_spend": "花费差值(修改-基准)【多花为正】",
            "广告花费": "当前实际广告花费"
        })

        for col in df_show.columns:
            df_show[col] = pd.to_numeric(df_show[col], errors="coerce").fillna(df_show[col])
        df_show = df_show.round(2)

        format_dict = {}
        for col in df_show.columns:
            if pd.api.types.is_numeric_dtype(df_show[col]):
                format_dict[col] = "{:.2f}"

        show_cols = [
            "MSKU", "品名", "销售额",
            "当前实际TACOS(%)", "当前实际广告花费",
            "单品基准TACOS(%)【基准只读】", "基准广告花费【基准只读】",
            "修改的TACOS(%)【可编辑】", "修改TACOS的广告花费",
            "花费差值(修改-基准)【多花为正】"
        ]
        show_cols = [c for c in show_cols if c in df_show.columns]
        df_show = df_show[show_cols].sort_values("销售额", ascending=False)

        def color_diff(s):
            colors = []
            for v in s:
                if v == "-" or pd.isna(v):
                    colors.append("")
                elif float(v) > 1:
                    colors.append("background-color: #ffcccc; color: #c41e3a; font-weight:bold")
                elif float(v) < -1:
                    colors.append("background-color: #d4edda; color: #00875a; font-weight:bold")
                else:
                    colors.append("")
            return colors

        if "花费差值(修改-基准)【多花为正】" in df_show.columns:
            styled_df = df_show.style.format(format_dict).apply(
                color_diff, subset=["花费差值(修改-基准)【多花为正】"]
            )
        else:
            styled_df = df_show.style

        st.dataframe(styled_df, use_container_width=True, height=450)

st.divider()
