import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import requests
from datetime import date
import re

# ── Configuración de página ────────────────────────────────────────────────────
st.set_page_config(
    page_title="Dashboard Ventas & Cobranzas · GEDESA",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Constantes ─────────────────────────────────────────────────────────────────
API_VENTAS    = "https://ccc.admintotal.com.bo/api/ventas-costos?sociedad=SBOGEDESA"
API_COBRANZAS = "https://ccc.admintotal.com.bo/api/cobranzas?sociedad=SBOGEDESA"
AÑO = 2026
MESES_NOM = {1:"Ene",2:"Feb",3:"Mar",4:"Abr",5:"May",6:"Jun",
             7:"Jul",8:"Ago",9:"Sep",10:"Oct",11:"Nov",12:"Dic"}

V_ALIASES = {
    "Fecha":     ["Fecha","TaxDate","fecha","FECHA","taxdate"],
    "Cliente":   ["Cliente","CardName","Razón Social","RazonSocial","cardname","razon_social"],
    "Canal":     ["Canal","GroupName","Grupo","GRUPO","groupname"],
    "Vendedor":  ["Vendedor","SlpName","Vendedor Factura","slpname"],
    "Region":    ["Region","Región","Ciudad Almacen","Ciudad","CUIDAD","ciudad_almacen","ciudad_vendedor"],
    "UN":        ["UN","U_Centro","Unidad","UNIDAD","CENTRO","u_centro"],
    "Linea":     ["Linea","U_ALinea","Línea","u_alinea"],
    "Marca":     ["Marca","U_AMarca","u_amarca"],
    "Sociedad":  ["Sociedad","SOCIEDAD","Empresa","EMPRESA"],
    "Cantidad":  ["Cantidad","Quantity","Cant","quantity"],
    "Venta_Bs":  ["Venta_Bs","Total Bruto Bs","Venta","Monto","total_bruto_bs"],
    "DocNum":    ["DocNum","Factura","NumDoc","docnum"],
    "Anulado":   ["Anulado","ANULADO","anulado"],
}
C_ALIASES = {
    "Fecha":       ["Fecha","fecha","FechaPago"],
    "Cliente":     ["Cliente","CardName","card_name"],
    "Vendedor":    ["Vendedor","Vendedor Factura","Vendedor Pago","SlpName","vendedor_factura"],
    "Region":      ["Region","Región","Ciudad Factura","Ciudad Pago","Ciudad","ciudad_pago"],
    "UN":          ["UN","UNIDAD","UN factura","UN Pago","Unidad","CENTRO","un_factura"],
    "Sociedad":    ["Sociedad","SOCIEDAD","Empresa","EMPRESA"],
    "Cobranza_Bs": ["Cobranza_Bs","Ingreso Bs","Cobranza","Monto","ingreso_bs"],
    "DocNum":      ["DocNum","Factura","NumDoc","doc_num"],
}
COLORS = ["#38bdf8","#22d3ee","#34d399","#a78bfa","#f472b6",
          "#f59e0b","#ef4444","#fbbf24","#60a5fa","#10b981","#eab308","#14b8a6"]

# ── Helpers ────────────────────────────────────────────────────────────────────
def to_num(v):
    if v is None or v == "":
        return 0.0
    s = str(v).strip()
    if re.match(r"^\d{1,3}(\.\d{3})*(,\d*)?$", s):
        s = s.replace(".", "").replace(",", ".")
    elif re.match(r"^\d+(,\d+)?$", s):
        s = s.replace(",", ".")
    s = re.sub(r"[^\d.-]", "", s)
    try:
        return float(s)
    except ValueError:
        return 0.0

def map_row(row: dict, aliases: dict) -> dict:
    low = {k.lower().strip(): v for k, v in row.items()}
    out = {}
    for key, alts in aliases.items():
        for a in alts:
            if a.lower() in low:
                out[key] = low[a.lower()]
                break
        if key not in out:
            out[key] = None
    return out

def fmt_bs(n):
    if n is None or (isinstance(n, float) and pd.isna(n)):
        return "-"
    return "Bs " + f"{n:,.0f}".replace(",", ".")

def fmt_pct(n):
    if n is None or (isinstance(n, float) and pd.isna(n)):
        return "-"
    return f"{n * 100:.1f}%"

def layout_dark():
    return dict(
        paper_bgcolor="#111827", plot_bgcolor="#111827",
        font=dict(color="#cbd5e1", family="Inter, system-ui, sans-serif"),
        xaxis=dict(gridcolor="#1e293b", linecolor="#263142", zerolinecolor="#263142"),
        yaxis=dict(gridcolor="#1e293b", linecolor="#263142", zerolinecolor="#263142"),
        legend=dict(bgcolor="#111827", bordercolor="#263142", borderwidth=1),
        margin=dict(l=10, r=10, t=40, b=10),
    )

# ── Carga de datos (caché 24 horas) ───────────────────────────────────────────
@st.cache_data(ttl=86400, show_spinner=False)
def load_ventas():
    try:
        r = requests.get(API_VENTAS, timeout=60, headers={"Accept": "application/json"})
        r.raise_for_status()
        j = r.json()
        arr = j if isinstance(j, list) else j.get("tabla", j.get("data", j.get("rows", [])))
        if not isinstance(arr, list):
            return pd.DataFrame(), "Respuesta inesperada de la API"
    except Exception as e:
        return pd.DataFrame(), str(e)

    rows = []
    for rec in arr:
        anulado = str(rec.get("ANULADO", rec.get("Anulado", rec.get("anulado", "N")))).upper()
        if anulado in ("Y", "S"):
            continue
        m = map_row(rec, V_ALIASES)
        fecha = pd.to_datetime(m.get("Fecha"), errors="coerce", dayfirst=False)
        if pd.isna(fecha) or fecha.year != AÑO:
            continue
        rows.append({
            "Fecha":    fecha.date(),
            "Anio":     fecha.year,
            "Mes":      fecha.month,
            "MesLabel": f"{fecha.month:02d}-{MESES_NOM[fecha.month]}",
            "DocNum":   str(m.get("DocNum") or ""),
            "Cliente":  str(m.get("Cliente") or ""),
            "Canal":    str(m.get("Canal") or ""),
            "Vendedor": str(m.get("Vendedor") or ""),
            "Region":   str(m.get("Region") or ""),
            "UN":       str(m.get("UN") or ""),
            "Linea":    str(m.get("Linea") or ""),
            "Marca":    str(m.get("Marca") or ""),
            "Sociedad": str(m.get("Sociedad") or "SBOGEDESA"),
            "Cantidad": to_num(m.get("Cantidad")),
            "Venta_Bs": to_num(m.get("Venta_Bs")),
        })
    df = pd.DataFrame(rows)
    return df, None

@st.cache_data(ttl=86400, show_spinner=False)
def load_cobranzas():
    try:
        r = requests.get(API_COBRANZAS, timeout=60, headers={"Accept": "application/json"})
        r.raise_for_status()
        j = r.json()
        arr = j if isinstance(j, list) else j.get("tabla", j.get("data", j.get("rows", [])))
        if not isinstance(arr, list):
            return pd.DataFrame(), "Respuesta inesperada de la API"
    except Exception as e:
        return pd.DataFrame(), str(e)

    rows = []
    for rec in arr:
        m = map_row(rec, C_ALIASES)
        fecha = pd.to_datetime(m.get("Fecha"), errors="coerce", dayfirst=False)
        if pd.isna(fecha) or fecha.year != AÑO:
            continue
        rows.append({
            "Fecha":       fecha.date(),
            "Anio":        fecha.year,
            "Mes":         fecha.month,
            "MesLabel":    f"{fecha.month:02d}-{MESES_NOM[fecha.month]}",
            "DocNum":      str(m.get("DocNum") or ""),
            "Cliente":     str(m.get("Cliente") or ""),
            "Vendedor":    str(m.get("Vendedor") or ""),
            "Region":      str(m.get("Region") or ""),
            "UN":          str(m.get("UN") or ""),
            "Sociedad":    str(m.get("Sociedad") or "SBOGEDESA"),
            "Cobranza_Bs": to_num(m.get("Cobranza_Bs")),
        })
    df = pd.DataFrame(rows)
    return df, None

# ── Aplicar filtros ────────────────────────────────────────────────────────────
def filtrar_ventas(df, desde, hasta, meses_num, socs, regs, uns, canales, vends, cliente, lineas, marcas):
    if df.empty:
        return df
    mask = (df["Fecha"] >= desde) & (df["Fecha"] <= hasta)
    if meses_num:  mask &= df["Mes"].isin(meses_num)
    if socs:       mask &= df["Sociedad"].isin(socs)
    if regs:       mask &= df["Region"].isin(regs)
    if uns:        mask &= df["UN"].isin(uns)
    if canales:    mask &= df["Canal"].isin(canales)
    if vends:      mask &= df["Vendedor"].isin(vends)
    if cliente:    mask &= df["Cliente"].str.contains(cliente, case=False, na=False)
    if lineas:     mask &= df["Linea"].isin(lineas)
    if marcas:     mask &= df["Marca"].isin(marcas)
    return df[mask].copy()

def filtrar_cobr(df, desde, hasta, meses_num, socs, regs, uns, vends, cliente):
    if df.empty:
        return df
    mask = (df["Fecha"] >= desde) & (df["Fecha"] <= hasta)
    if meses_num: mask &= df["Mes"].isin(meses_num)
    if socs:      mask &= df["Sociedad"].isin(socs)
    if regs:      mask &= df["Region"].isin(regs)
    if uns:       mask &= df["UN"].isin(uns)
    if vends:     mask &= df["Vendedor"].isin(vends)
    if cliente:   mask &= df["Cliente"].str.contains(cliente, case=False, na=False)
    return df[mask].copy()

# ── App principal ──────────────────────────────────────────────────────────────
def main():
    st.title("📊 Dashboard Ejecutivo · Ventas & Cobranzas 2026")
    st.caption("Moneda: Bs · Fuente: API ccc.admintotal.com.bo · Datos filtrados al año 2026")

    # Cargar datos
    with st.spinner("🔄 Conectando a la API..."):
        df_v, err_v = load_ventas()
        df_c, err_c = load_cobranzas()

    # Barra de estado
    col_s1, col_s2, col_s3 = st.columns([3, 3, 2])
    with col_s1:
        if err_v:
            st.error(f"❌ Ventas: {err_v}")
        elif df_v.empty:
            st.warning("⚠️ Ventas: sin registros 2026")
        else:
            st.success(f"✅ Ventas: {len(df_v):,} registros")
    with col_s2:
        if err_c:
            st.error(f"❌ Cobranzas: {err_c}")
        elif df_c.empty:
            st.warning("⚠️ Cobranzas: sin registros 2026")
        else:
            st.success(f"✅ Cobranzas: {len(df_c):,} registros")
    with col_s3:
        if st.button("🔄 Actualizar datos"):
            st.cache_data.clear()
            st.rerun()

    if df_v.empty and df_c.empty:
        st.error("No hay datos disponibles. Verifique la conexión a la API.")
        return

    # ── Sidebar: filtros ──────────────────────────────────────────────────────
    with st.sidebar:
        st.header("🔍 Filtros")
        hoy = date.today()

        f_desde = st.date_input("Desde", value=date(AÑO, 1, 1),
                                min_value=date(AÑO, 1, 1), max_value=hoy)
        f_hasta = st.date_input("Hasta", value=hoy,
                                min_value=date(AÑO, 1, 1), max_value=hoy)

        all_meses = sorted(set(
            list(df_v["Mes"].dropna().unique() if not df_v.empty else []) +
            list(df_c["Mes"].dropna().unique() if not df_c.empty else [])
        ))
        meses_opts = {f"{int(m):02d}-{MESES_NOM[int(m)]}": int(m) for m in all_meses}
        sel_meses_labels = st.multiselect("Mes", list(meses_opts.keys()))
        meses_num = [meses_opts[l] for l in sel_meses_labels]

        all_soc = sorted(set(
            list(df_v["Sociedad"].dropna().unique() if not df_v.empty else []) +
            list(df_c["Sociedad"].dropna().unique() if not df_c.empty else [])
        ))
        sel_soc = st.multiselect("Sociedad / Empresa", all_soc)

        all_reg = sorted(set(
            list(df_v["Region"].dropna().unique() if not df_v.empty else []) +
            list(df_c["Region"].dropna().unique() if not df_c.empty else [])
        ))
        sel_reg = st.multiselect("Región / Ciudad", all_reg)

        all_un = sorted(set(
            list(df_v["UN"].dropna().unique() if not df_v.empty else []) +
            list(df_c["UN"].dropna().unique() if not df_c.empty else [])
        ))
        sel_un = st.multiselect("Unidad de Negocio", all_un)

        all_canal = sorted(df_v["Canal"].dropna().unique()) if not df_v.empty else []
        sel_canal = st.multiselect("Canal", all_canal)

        all_vend = sorted(set(
            list(df_v["Vendedor"].dropna().unique() if not df_v.empty else []) +
            list(df_c["Vendedor"].dropna().unique() if not df_c.empty else [])
        ))
        sel_vend = st.multiselect("Vendedor", all_vend)

        txt_cliente = st.text_input("Cliente (contiene)", "")

        all_linea = sorted(df_v["Linea"].dropna().unique()) if not df_v.empty else []
        sel_linea = st.multiselect("Línea", all_linea)

        all_marca = sorted(df_v["Marca"].dropna().unique()) if not df_v.empty else []
        sel_marca = st.multiselect("Marca / Proveedor", all_marca)

        st.markdown("---")
        st.caption(f"Datos al: {hoy.strftime('%d/%m/%Y')}")
        st.caption("Actualización automática: diaria")

    # Aplicar filtros
    fv = filtrar_ventas(df_v, f_desde, f_hasta, meses_num, sel_soc, sel_reg,
                        sel_un, sel_canal, sel_vend, txt_cliente, sel_linea, sel_marca)
    fc = filtrar_cobr(df_c, f_desde, f_hasta, meses_num, sel_soc, sel_reg,
                      sel_un, sel_vend, txt_cliente)

    tot_v  = fv["Venta_Bs"].sum()    if not fv.empty else 0.0
    tot_c  = fc["Cobranza_Bs"].sum() if not fc.empty else 0.0
    saldo  = tot_v - tot_c
    ratio  = tot_c / tot_v if tot_v > 0 else None
    facturas = fv["DocNum"].nunique() if not fv.empty else 0
    cobros   = len(fc)
    ticket   = tot_v / facturas if facturas > 0 else 0.0

    # ── KPIs ─────────────────────────────────────────────────────────────────
    st.markdown("### 📈 KPIs")
    k = st.columns(6)
    k[0].metric("Ventas totales",      fmt_bs(tot_v))
    k[1].metric("Cobranzas totales",   fmt_bs(tot_c))
    k[2].metric("Saldo (V − C)",       fmt_bs(saldo),
                delta="sin cobrar" if saldo > 0 else ("cobrado de más" if saldo < 0 else None))
    k[3].metric("% Cobranza / Venta",  fmt_pct(ratio) if ratio is not None else "N/D")
    k[4].metric("Ticket promedio",     fmt_bs(ticket), delta=f"{facturas:,} facturas")
    k[5].metric("Facturas / Cobros",   f"{facturas:,} / {cobros:,}")

    st.markdown("---")

    # ── Gráficos: Por mes ─────────────────────────────────────────────────────
    st.markdown("### 📅 Por mes")
    col1, col2 = st.columns(2)

    mes_idx = list(range(1, 13))
    mes_labels = [f"{m:02d}-{MESES_NOM[m]}" for m in mes_idx]
    v_mes = fv.groupby("Mes")["Venta_Bs"].sum().reindex(mes_idx, fill_value=0) if not fv.empty else pd.Series(0, index=mes_idx)
    c_mes = fc.groupby("Mes")["Cobranza_Bs"].sum().reindex(mes_idx, fill_value=0) if not fc.empty else pd.Series(0, index=mes_idx)

    fig_mes = go.Figure()
    fig_mes.add_bar(name="Ventas",    x=mes_labels, y=v_mes.values, marker_color="#38bdf8")
    fig_mes.add_bar(name="Cobranzas", x=mes_labels, y=c_mes.values, marker_color="#22d3ee")
    fig_mes.update_layout(**layout_dark(), title="Ventas vs Cobranzas por mes",
                          barmode="group", height=300)
    fig_mes.update_yaxes(tickformat=",.0f")
    col1.plotly_chart(fig_mes, use_container_width=True)

    ratio_mes = [c_mes[m] / v_mes[m] * 100 if v_mes[m] > 0 else None for m in mes_idx]
    fig_ratio = go.Figure()
    fig_ratio.add_scatter(name="% Cobr/Venta", x=mes_labels, y=ratio_mes,
                          mode="lines+markers", line=dict(color="#34d399", width=2),
                          fill="tozeroy", fillcolor="rgba(52,211,153,0.15)")
    fig_ratio.update_layout(**layout_dark(), title="% Cobranza sobre Venta por mes", height=300)
    fig_ratio.update_yaxes(ticksuffix="%")
    col2.plotly_chart(fig_ratio, use_container_width=True)

    # ── Gráficos: Top Vendedores ──────────────────────────────────────────────
    st.markdown("### 👥 Top 10 Vendedores")
    col3, col4 = st.columns(2)

    if not fv.empty:
        tv_v = fv.groupby("Vendedor")["Venta_Bs"].sum().nlargest(10).reset_index()
        fig_tv = px.bar(tv_v, x="Venta_Bs", y="Vendedor", orientation="h",
                        color_discrete_sequence=["#38bdf8"], title="Por Ventas")
        fig_tv.update_layout(**layout_dark(), height=340, showlegend=False)
        fig_tv.update_xaxes(tickformat=",.0f")
        col3.plotly_chart(fig_tv, use_container_width=True)

    if not fc.empty:
        tv_c = fc.groupby("Vendedor")["Cobranza_Bs"].sum().nlargest(10).reset_index()
        fig_tc = px.bar(tv_c, x="Cobranza_Bs", y="Vendedor", orientation="h",
                        color_discrete_sequence=["#22d3ee"], title="Por Cobranzas")
        fig_tc.update_layout(**layout_dark(), height=340, showlegend=False)
        fig_tc.update_xaxes(tickformat=",.0f")
        col4.plotly_chart(fig_tc, use_container_width=True)

    # ── Gráficos: Top Clientes ────────────────────────────────────────────────
    st.markdown("### 🏢 Top 10 Clientes")
    col5, col6 = st.columns(2)

    if not fv.empty:
        v_cli = fv[fv["Cliente"].str.strip() != ""]
        tc_v  = v_cli.groupby("Cliente")["Venta_Bs"].sum().nlargest(10).reset_index()
        fig_cv = px.bar(tc_v, x="Venta_Bs", y="Cliente", orientation="h",
                        color_discrete_sequence=["#a78bfa"], title="Por Ventas")
        fig_cv.update_layout(**layout_dark(), height=340, showlegend=False)
        fig_cv.update_xaxes(tickformat=",.0f")
        col5.plotly_chart(fig_cv, use_container_width=True)

    if not fc.empty:
        c_cli = fc[fc["Cliente"].str.strip() != ""]
        tc_c  = c_cli.groupby("Cliente")["Cobranza_Bs"].sum().nlargest(10).reset_index()
        fig_cc = px.bar(tc_c, x="Cobranza_Bs", y="Cliente", orientation="h",
                        color_discrete_sequence=["#f472b6"], title="Por Cobranzas")
        fig_cc.update_layout(**layout_dark(), height=340, showlegend=False)
        fig_cc.update_xaxes(tickformat=",.0f")
        col6.plotly_chart(fig_cc, use_container_width=True)

    # ── Gráficos: UN y Canal ──────────────────────────────────────────────────
    st.markdown("### 🏭 Unidad de Negocio & Canal")
    col7, col8, col9 = st.columns(3)

    if not fv.empty:
        un_v = fv.groupby("UN")["Venta_Bs"].sum().reset_index()
        fig_unv = px.pie(un_v, values="Venta_Bs", names="UN", hole=0.45,
                         title="Ventas por UN", color_discrete_sequence=COLORS)
        fig_unv.update_layout(**layout_dark(), height=320)
        col7.plotly_chart(fig_unv, use_container_width=True)

    if not fc.empty:
        un_c = fc.groupby("UN")["Cobranza_Bs"].sum().reset_index()
        fig_unc = px.pie(un_c, values="Cobranza_Bs", names="UN", hole=0.45,
                         title="Cobranzas por UN", color_discrete_sequence=COLORS)
        fig_unc.update_layout(**layout_dark(), height=320)
        col8.plotly_chart(fig_unc, use_container_width=True)

    if not fv.empty:
        canal = fv.groupby("Canal")["Venta_Bs"].sum().nlargest(10).reset_index()
        fig_canal = px.bar(canal, x="Venta_Bs", y="Canal", orientation="h",
                           color_discrete_sequence=["#34d399"], title="Ventas por Canal")
        fig_canal.update_layout(**layout_dark(), height=320, showlegend=False)
        fig_canal.update_xaxes(tickformat=",.0f")
        col9.plotly_chart(fig_canal, use_container_width=True)

    # ── Gráficos: Por Región ──────────────────────────────────────────────────
    st.markdown("### 🗺️ Por Región")
    regs = sorted(set(
        list(fv["Region"].dropna().unique() if not fv.empty else []) +
        list(fc["Region"].dropna().unique() if not fc.empty else [])
    ))
    if regs:
        v_reg = [fv[fv["Region"] == r]["Venta_Bs"].sum()    if not fv.empty else 0 for r in regs]
        c_reg = [fc[fc["Region"] == r]["Cobranza_Bs"].sum() if not fc.empty else 0 for r in regs]
        fig_reg = go.Figure()
        fig_reg.add_bar(name="Ventas",    x=regs, y=v_reg, marker_color="#38bdf8")
        fig_reg.add_bar(name="Cobranzas", x=regs, y=c_reg, marker_color="#22d3ee")
        fig_reg.update_layout(**layout_dark(), title="Ventas vs Cobranzas por Región",
                              barmode="group", height=320)
        fig_reg.update_yaxes(tickformat=",.0f")
        st.plotly_chart(fig_reg, use_container_width=True)

    # ── Insights ──────────────────────────────────────────────────────────────
    st.markdown("### 💡 Insights automáticos")
    insights = []

    if not fv.empty:
        top3 = fv.groupby("Vendedor")["Venta_Bs"].sum().nlargest(3)
        if len(top3):
            n, val = list(top3.index), list(top3.values)
            t = f"🏆 **VENDEDORES** Top ventas: **{n[0]}** ({fmt_bs(val[0])})"
            if len(n) > 1:
                t += f", {n[1]} ({fmt_bs(val[1])})"
            insights.append(t)

    if not fv.empty and not fc.empty:
        vv_map = fv.groupby("Vendedor")["Venta_Bs"].sum()
        cv_map = fc.groupby("Vendedor")["Cobranza_Bs"].sum()
        ratios = []
        for vd in vv_map.index:
            vval = vv_map[vd]
            cval = cv_map.get(vd, 0)
            if vval >= 100_000:
                ratios.append((vd, cval / vval, vval))
        ratios.sort(key=lambda x: -x[1])
        if ratios:
            insights.append(f"💰 **CASH** Mejor tasa cobranza/venta: **{ratios[0][0]}** ({fmt_pct(ratios[0][1])} · venta {fmt_bs(ratios[0][2])})")
        if len(ratios) > 1:
            insights.append(f"⚠️ **RIESGO** Menor tasa: **{ratios[-1][0]}** ({fmt_pct(ratios[-1][1])} · venta {fmt_bs(ratios[-1][2])})")

    if not fv.empty:
        vr = fv[fv["Cliente"].str.strip() != ""]
        tot_vr = vr["Venta_Bs"].sum()
        top5 = vr.groupby("Cliente")["Venta_Bs"].sum().nlargest(5).sum()
        if tot_vr > 0:
            insights.append(f"🏢 **CONCENTRACIÓN** Top 5 clientes = **{fmt_pct(top5/tot_vr)}** de ventas ({fmt_bs(top5)})")

    if tot_v > 0:
        r_global = tot_c / tot_v
        sem = "🟢" if r_global >= 0.95 else ("🟡" if r_global >= 0.80 else "🔴")
        insights.append(f"{sem} **GLOBAL** Cobrado = **{fmt_pct(r_global)}** de lo facturado.")

    if insights:
        for ins in insights:
            st.markdown(f"- {ins}")
    else:
        st.info("Sin suficientes datos para generar insights con los filtros actuales.")

    st.markdown("---")

    # ── Tablas de detalle ─────────────────────────────────────────────────────
    st.markdown("### 📄 Detalle")
    tab_v, tab_c = st.tabs(["📦 Ventas", "💵 Cobranzas"])

    with tab_v:
        if not fv.empty:
            cols_v = ["Fecha","DocNum","Cliente","Canal","Vendedor","Region",
                      "UN","Linea","Marca","Cantidad","Venta_Bs","Sociedad"]
            cols_v = [col for col in cols_v if col in fv.columns]
            show_v = fv[cols_v].sort_values("Fecha", ascending=False).copy()
            show_v["Venta_Bs"] = show_v["Venta_Bs"].apply(lambda x: f"{x:,.2f}")
            st.dataframe(show_v, use_container_width=True, height=420)
            csv_v = fv[cols_v].to_csv(index=False).encode("utf-8")
            st.download_button("⬇ Exportar Ventas CSV", csv_v,
                               f"ventas_2026_{hoy}.csv", "text/csv", key="dl_v")
        else:
            st.info("Sin ventas con los filtros actuales.")

    with tab_c:
        if not fc.empty:
            cols_c = ["Fecha","DocNum","Cliente","Vendedor","Region","UN","Cobranza_Bs","Sociedad"]
            cols_c = [col for col in cols_c if col in fc.columns]
            show_c = fc[cols_c].sort_values("Fecha", ascending=False).copy()
            show_c["Cobranza_Bs"] = show_c["Cobranza_Bs"].apply(lambda x: f"{x:,.2f}")
            st.dataframe(show_c, use_container_width=True, height=420)
            csv_c = fc[cols_c].to_csv(index=False).encode("utf-8")
            st.download_button("⬇ Exportar Cobranzas CSV", csv_c,
                               f"cobranzas_2026_{hoy}.csv", "text/csv", key="dl_c")
        else:
            st.info("Sin cobranzas con los filtros actuales.")

if __name__ == "__main__":
    main()
