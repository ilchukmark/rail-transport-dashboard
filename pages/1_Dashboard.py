import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Дашборд: вартість залізниць", layout="wide")

COST = "CPI adjusted (mil GBP)"          # вартість, млн £ з поправкою на інфляцію
COST_MILE = "Cost per mile (mil GBP)"    # вартість 1 милі, млн £
LENGTH = "Length (Miles)"


@st.cache_data
def load_data():
    df = pd.read_csv("data_RailTransport.csv", encoding="utf-8-sig")

    for col in ["Start planning", "Start Construction", "End Year"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    df.loc[~df["Environment"].isin(["Urban", "Suburban"]), "Environment"] = "Suburban"

    # "88%" -> 88. В одному рядку записано 0.23 замість 23%, тому множимо на 100
    raw = df["Tunnel percentage"].astype(str)
    tunnel = pd.to_numeric(raw.str.rstrip("%"), errors="coerce")
    tunnel = tunnel.where(raw.str.endswith("%"), tunnel * 100)
    df["Tunnel %"] = tunnel.round()

    df["Тунель"] = pd.cut(
        df["Tunnel %"],
        bins=[-1, 0, 50, 99, 100],
        labels=["0% (без тунелю)", "1-50%", "51-99%", "100% (повністю в тунелі)"],
    )
    return df


df = load_data()

st.title("Дашборд: скільки коштує рейковий транспорт")
st.write(
    "Тут можна відфільтрувати проєкти в лівій панелі. Усі показники і графіки "
    "перебудовуються під вибрані фільтри. Вартість подано в мільйонах фунтів стерлінгів "
    "з поправкою на інфляцію, протяжність у милях (1 миля = 1.609 км)."
)

# ---------- Фільтри ----------
st.sidebar.header("Фільтри дашборду")

years = df["Start Construction"].dropna()
year_from, year_to = st.sidebar.slider(
    "Рік початку будівництва",
    min_value=int(years.min()),
    max_value=int(years.max()),
    value=(int(years.min()), int(years.max())),
)
unknown_count = df["Start Construction"].isna().sum()
keep_unknown = st.sidebar.checkbox(
    f"Показувати проєкти з невідомим роком початку ({unknown_count} шт.)", value=True
)

countries = sorted(df["Country"].unique())
chosen_countries = st.sidebar.multiselect("Країни", countries, default=countries)

line_types = sorted(df["Type of Line"].unique())
chosen_lines = st.sidebar.multiselect("Тип лінії", line_types, default=line_types)

project_types = sorted(df["Type of project"].unique())
chosen_projects = st.sidebar.multiselect("Тип проєкту", project_types, default=project_types)

statuses = sorted(df["Status"].unique())
chosen_statuses = st.sidebar.multiselect("Статус", statuses, default=statuses)

year_ok = df["Start Construction"].between(year_from, year_to).fillna(False)
if keep_unknown:
    year_ok = year_ok | df["Start Construction"].isna()

f = df[
    year_ok
    & df["Country"].isin(chosen_countries)
    & df["Type of Line"].isin(chosen_lines)
    & df["Type of project"].isin(chosen_projects)
    & df["Status"].isin(chosen_statuses)
]

if f.empty:
    st.warning("За цими фільтрами немає жодного проєкту. Зміни фільтри зліва.")
    st.stop()

# ---------- Короткі показники ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Проєктів", f"{len(f)} з {len(df)}")
c2.metric("Сумарна протяжність", f"{f[LENGTH].sum():,.0f} миль".replace(",", " "))
c3.metric("Сумарна вартість", f"{f[COST].sum() / 1000:.0f} млрд £")
c4.metric("Медіана ціни 1 милі", f"{f[COST_MILE].median():.0f} млн £")

# ---------- Графік 1 ----------
st.subheader("1. Ціна однієї милі за країнами")
by_country = (
    f.groupby("Country")[COST_MILE]
    .agg(["median", "count"])
    .reset_index()
    .sort_values("median", ascending=False)
)
fig1 = px.bar(
    by_country,
    x="Country",
    y="median",
    text="median",
    hover_data={"count": True},
    labels={"Country": "Країна", "median": "Медіана, млн £ за милю", "count": "Проєктів"},
)
fig1.update_traces(texttemplate="%{text:.0f}")
st.plotly_chart(fig1, width="stretch")
st.write(
    "Беру медіану, а не середнє: один дуже дорогий проєкт сильно тягне середнє вгору. "
    f"Найдорожча миля зараз у країні {by_country.iloc[0]['Country']} "
    f"({by_country.iloc[0]['median']:.0f} млн £), найдешевша у країні "
    f"{by_country.iloc[-1]['Country']} ({by_country.iloc[-1]['median']:.0f} млн £)."
)

# ---------- Графік 2 ----------
st.subheader("2. Протяжність і загальна вартість")
fig2 = px.scatter(
    f,
    x=LENGTH,
    y=COST,
    color="Type of Line",
    size="Number of Stations",
    size_max=30,
    hover_name="Project title",
    hover_data=["Country", "City"],
    log_x=True,
    log_y=True,
    labels={
        LENGTH: "Протяжність, милі (логарифмічна шкала)",
        COST: "Вартість, млн £ (логарифмічна шкала)",
        "Type of Line": "Тип лінії",
        "Number of Stations": "Станцій, шт.",
    },
)
st.plotly_chart(fig2, width="stretch")
st.write(
    "Кожна точка це один проєкт, розмір точки показує кількість станцій. Шкали логарифмічні, "
    "бо проєкти відрізняються в сотні разів. Довші лінії зазвичай дорожчі, але точки сильно "
    "розкидані: лінія однакової довжини може коштувати в 10 разів більше або менше. "
    "Наведи курсор на точку, щоб побачити назву проєкту."
)

# ---------- Графік 3 ----------
st.subheader("3. Як тунель впливає на ціну милі")
by_tunnel = f.groupby("Тунель", observed=True)[COST_MILE].agg(["median", "count"]).reset_index()
fig3 = px.bar(
    by_tunnel,
    x="Тунель",
    y="median",
    text="median",
    hover_data={"count": True},
    labels={"Тунель": "Яка частина лінії в тунелі", "median": "Медіана, млн £ за милю", "count": "Проєктів"},
)
fig3.update_traces(texttemplate="%{text:.0f}")
st.plotly_chart(fig3, width="stretch")
st.write(
    "Що більша частина лінії йде під землею, то дорожча кожна миля. "
    "Лінії без тунелю (трамваї, електрифікація) коштують у рази менше."
)

# ---------- Графік 4 ----------
st.subheader("4. Скільки проєктів починали будувати щороку")
by_year = f.dropna(subset=["Start Construction"]).groupby(["Start Construction", "Status"]).size().reset_index(name="count")
fig4 = px.bar(
    by_year,
    x="Start Construction",
    y="count",
    color="Status",
    labels={"Start Construction": "Рік початку будівництва", "count": "Проєктів, шт.", "Status": "Статус"},
)
st.plotly_chart(fig4, width="stretch")
st.write(
    "Тут видно, в які роки стартувало найбільше проєктів і скільки з них уже завершено. "
    "Проєкти, початі після 2018 року, здебільшого ще будуються."
)

# ---------- Графік 5 ----------
st.subheader("5. Ціна милі за типом лінії")
fig5 = px.box(
    f,
    x="Type of Line",
    y=COST_MILE,
    points="all",
    hover_name="Project title",
    log_y=True,
    labels={"Type of Line": "Тип лінії", COST_MILE: "Ціна милі, млн £ (логарифмічна шкала)"},
)
st.plotly_chart(fig5, width="stretch")
st.write(
    "Коробка показує, де лежить половина проєктів, лінія всередині це медіана. "
    "Метро і легке метро найдорожчі, бо їх здебільшого будують у тунелях. Трамвай найдешевший."
)

# ---------- Висновки ----------
st.header("Висновки (за всім датасетом, без фільтрів)")
st.markdown(
    """
- У датасеті 138 проєктів у 14 країнах. Медіанна ціна однієї милі 186 млн £.
- Найдорожче будують у США: медіана 769 млн £ за милю. Чотири найдорожчі за милю
  проєкти всі в Нью-Йорку, рекорд у East Side Access (5 244 млн £ за милю).
- Найдешевше у Франції (48 млн £ за милю), бо там багато трамвайних ліній.
- Головне, що робить лінію дорогою, це тунель. Миля без тунелю коштує в медіані 50 млн £,
  миля повністю в тунелі 323 млн £, тобто приблизно в 6 разів більше.
- Найдорожчі проєкти загалом: HS2 Phase 1 (53 101 млн £) і Grand Paris Express (43 318 млн £).
- Ціна милі з роками росте: у проєктів, початих у 2020-2024 роках, медіана 299 млн £,
  а у початих у 2010-2014 роках 195 млн £ (уже з поправкою на інфляцію).
"""
)

# ---------- Дані ----------
st.header("Дані")
with st.expander(f"Показати відфільтровану таблицю ({len(f)} рядків)"):
    st.dataframe(f, width="stretch")
    st.download_button(
        "Завантажити як CSV",
        f.to_csv(index=False).encode("utf-8-sig"),
        file_name="rail_filtered.csv",
        mime="text/csv",
    )
