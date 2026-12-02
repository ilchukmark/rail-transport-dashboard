import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Дашборд: вартість залізниць", layout="wide")

COST = "CPI adjusted (mil GBP)"          # вартість, млн £ з поправкою на інфляцію
COST_MILE = "Cost per mile (mil GBP)"    # вартість 1 милі, млн £
LENGTH = "Length (Miles)"

# Переклад значень з датасету, щоб на сторінці все було українською
COUNTRY_UA = {
    "Canada": "Канада", "US": "США", "France": "Франція", "Italy": "Італія",
    "Sweden": "Швеція", "UK": "Велика Британія", "Germany": "Німеччина",
    "Denmark": "Данія", "Norway": "Норвегія", "Australia": "Австралія",
    "Singapore": "Сінгапур", "Spain": "Іспанія", "Japan": "Японія",
    "South Korea": "Південна Корея",
}
LINE_UA = {
    "Metro/Underground": "Метро",
    "Medium-capacity rapid transit": "Легке метро",
    "Light Rail": "Легкорейковий транспорт",
    "heavy rail": "Приміська залізниця",
    "Tram": "Трамвай",
}
PROJECT_UA = {
    "New Line": "Нова лінія",
    "Line extension": "Продовження лінії",
    "New tunnel": "Новий тунель",
    "Electrification": "Електрифікація",
}
STATUS_UA = {
    "Complete": "Завершено",
    "In construction": "Будується",
    "Proposed": "Запропоновано",
    "Cancelled": "Скасовано",
}


def num(x, digits=0):
    """Число в українському форматі: пробіл між тисячами і десяткова кома."""
    return f"{x:,.{digits}f}".replace(",", " ").replace(".", ",")


@st.cache_data
def load_data():
    df = pd.read_csv("data_RailTransport.csv", encoding="utf-8-sig")

    for col in ["Start planning", "Start Construction", "End Year"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    df.loc[~df["Environment"].isin(["Urban", "Suburban"]), "Environment"] = "Suburban"

    df["Country"] = df["Country"].map(COUNTRY_UA)
    df["Type of Line"] = df["Type of Line"].map(LINE_UA)
    df["Type of project"] = df["Type of project"].map(PROJECT_UA)
    df["Status"] = df["Status"].map(STATUS_UA)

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
    "Фільтри в лівій панелі змінюють усі показники і графіки на цій сторінці. "
    "Вартість подано в мільйонах фунтів стерлінгів з поправкою на інфляцію, "
    "протяжність у милях (1 миля = 1,609 км)."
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
    st.warning("Жоден проєкт не підходить під ці фільтри. Змініть їх у лівій панелі.")
    st.stop()

# ---------- Короткі показники ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Проєктів, шт.", f"{len(f)} з {len(df)}")
c2.metric("Сумарна протяжність, милі", num(f[LENGTH].sum()))
c3.metric("Сумарна вартість, млрд £", num(f[COST].sum() / 1000))
c4.metric("Медіанна ціна 1 милі, млн £", num(f[COST_MILE].median()))


def show(fig):
    fig.update_layout(separators=", ")  # десяткова кома і пробіл між тисячами
    st.plotly_chart(fig, width="stretch")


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
show(fig1)
top, bottom = by_country.iloc[0], by_country.iloc[-1]
st.write(
    "Я беру медіану, а не середнє, бо один дуже дорогий проєкт сильно завищує середнє. "
    f"Найдорожча миля: {top['Country']}, {num(top['median'])} млн £. "
    f"Найдешевша: {bottom['Country']}, {num(bottom['median'])} млн £."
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
        "Country": "Країна",
        "City": "Місто",
    },
)
show(fig2)
st.write(
    "Кожна точка позначає один проєкт, а її розмір показує кількість станцій. "
    "Шкали логарифмічні, бо проєкти відрізняються в сотні разів. Довші лінії зазвичай "
    "дорожчі, але ціна ліній однакової довжини може відрізнятися в кілька разів. "
    "Назву проєкту видно, якщо навести курсор на точку."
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
    labels={"Тунель": "Частка лінії в тунелі", "median": "Медіана, млн £ за милю", "count": "Проєктів"},
)
fig3.update_traces(texttemplate="%{text:.0f}")
show(fig3)
st.write(
    "Що більша частина лінії проходить під землею, то дорожча кожна миля. "
    "Лінії без тунелю (трамваї, електрифікація) коштують у кілька разів менше."
)

# ---------- Графік 4 ----------
st.subheader("4. Скільки проєктів починали будувати щороку")
by_year = (
    f.dropna(subset=["Start Construction"])
    .groupby(["Start Construction", "Status"])
    .size()
    .reset_index(name="count")
)
fig4 = px.bar(
    by_year,
    x="Start Construction",
    y="count",
    color="Status",
    labels={"Start Construction": "Рік початку будівництва", "count": "Проєктів, шт.", "Status": "Статус"},
)
show(fig4)
st.write(
    "Графік показує, скільки проєктів стартувало кожного року і скільки з них уже завершено. "
    "Більшість проєктів, початих після 2018 року, ще будуються."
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
show(fig5)
st.write(
    "Прямокутник охоплює середню половину проєктів, лінія всередині позначає медіану, "
    "точки показують окремі проєкти. Найвища медіана в легкорейкового транспорту і метро. "
    "Трамвай найдешевший: він майже завжди йде по поверхні, без тунелів."
)

# ---------- Висновки ----------
st.header("Висновки за всім датасетом (без фільтрів)")
st.markdown(
    """
- У датасеті 138 проєктів з 14 країн. Медіанна ціна однієї милі становить 186 млн £.
- Найдорожче будують у США: медіана 769 млн £ за милю. Чотири проєкти з найвищою ціною
  милі розташовані в Нью-Йорку, рекорд належить East Side Access (5 244 млн £ за милю).
- Найдешевше будують у Франції (48 млн £ за милю). Серед французьких проєктів багато трамвайних ліній.
- Найбільше на ціну впливає тунель. Миля без тунелю коштує в медіані 50 млн £,
  а миля повністю в тунелі 323 млн £, приблизно в 6 разів більше.
- Найдорожчі проєкти загалом: HS2 Phase 1 (53 101 млн £) і Grand Paris Express (43 318 млн £).
- Будівництво дорожчає навіть з поправкою на інфляцію. Для проєктів, початих
  у 2010-2014 роках, медіана становила 195 млн £ за милю, а для початих у 2020-2024 роках 299 млн £.
"""
)

# ---------- Дані ----------
st.header("Дані")
with st.expander(f"Відфільтрована таблиця (рядків: {len(f)})"):
    st.dataframe(f, width="stretch")
    st.download_button(
        "Завантажити як CSV",
        f.to_csv(index=False).encode("utf-8-sig"),
        file_name="rail_filtered.csv",
        mime="text/csv",
    )
