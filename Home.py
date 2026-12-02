import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Rail Transport Infrastructure", layout="wide")

# Частина світу для кожної країни (у датасеті такої колонки немає)
REGIONS = {
    "Canada": "Північна Америка",
    "US": "Північна Америка",
    "France": "Європа",
    "Italy": "Європа",
    "Sweden": "Європа",
    "UK": "Європа",
    "Germany": "Європа",
    "Denmark": "Європа",
    "Norway": "Європа",
    "Spain": "Європа",
    "Singapore": "Азія",
    "Japan": "Азія",
    "South Korea": "Азія",
    "Australia": "Австралія та Океанія",
}


@st.cache_data
def load_data():
    df = pd.read_csv("data_RailTransport.csv", encoding="utf-8-sig")

    # Роки: "?" і "X" означають, що рік невідомий -> NaN
    for col in ["Start planning", "Start Construction", "End Year"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    # В одному рядку в колонці Environment стоїть назва лінії замість типу.
    # Це електрифікація Paris - Nogent-sur-Seine (58 миль), тобто лінія між містами.
    df.loc[~df["Environment"].isin(["Urban", "Suburban"]), "Environment"] = "Suburban"

    df["Region"] = df["Country"].map(REGIONS)
    return df


df = load_data()

st.title("Rail Transport Infrastructure")
st.write(
    f"У датасеті {len(df)} проєктів рейкового транспорту (метро, трамваї, приміські лінії) "
    f"з {df['Country'].nunique()} країн. Для простоти я називаю їх залізницями."
)

# ---------- Сайдбар: фільтри для другої вкладки ----------
st.sidebar.header("Фільтри")
st.sidebar.write("Ці фільтри змінюють таблицю на вкладці «Залізниці за фільтрами».")

st.sidebar.write("Скільки станцій має залізниця:")
stations_choice = st.sidebar.selectbox(
    "Кількість станцій",
    ["Всі значення", "1-10", "11-30", "31 і більше"],
)

st.sidebar.write("У якій частині світу розташована залізниця:")
region_choice = st.sidebar.radio(
    "Частина світу",
    ["Весь світ", "Європа", "Північна Америка", "Азія", "Австралія та Океанія"],
)

tab1, tab2 = st.tabs(["Огляд датасету", "Залізниці за фільтрами"])

# ---------- Вкладка 1 ----------
with tab1:
    st.write("Щоб переглянути весь датафрейм, натисніть кнопку нижче.")

    # Кнопка сама по собі "натиснута" лише один перезапуск сторінки.
    # Тому запам'ятовуємо стан у session_state, щоб таблиця не зникала,
    # коли користувач рухає слайдер.
    if "show_df" not in st.session_state:
        st.session_state.show_df = False
    if st.button("Показати / сховати датафрейм"):
        st.session_state.show_df = not st.session_state.show_df

    if st.session_state.show_df:
        years = df["End Year"].dropna()
        year_from, year_to = st.slider(
            "Рік завершення будівництва",
            min_value=int(years.min()),
            max_value=int(years.max()),
            value=(int(years.min()), int(years.max())),
        )
        shown = df[df["End Year"].between(year_from, year_to)]
        st.write(
            f"Показано {len(shown)} з {len(df)} залізниць. "
            f"Ще в {df['End Year'].isna().sum()} залізниць рік завершення невідомий, тому їх у таблиці немає."
        )
        st.dataframe(shown, width="stretch")

    st.subheader("Міські та міжміські залізниці")
    env_counts = (
        df["Environment"]
        .map({"Urban": "Міські", "Suburban": "Приміські та міжміські"})
        .value_counts()
        .reset_index()
    )
    env_counts.columns = ["Середовище", "Кількість, шт."]
    fig = px.pie(
        env_counts,
        names="Середовище",
        values="Кількість, шт.",
        title="Кількість залізниць за середовищем розташування, шт.",
    )
    fig.update_traces(textinfo="label+value+percent")
    fig.update_layout(separators=", ")  # десяткова кома, як прийнято в українській
    st.plotly_chart(fig, width="stretch")
    st.write(
        f"Міських залізниць {env_counts.iloc[0, 1]} з {len(df)}, тобто майже 9 з 10. "
        "Це метро і трамваї всередині міст. Приміських і міжміських ліній лише "
        f"{env_counts.iloc[1, 1]}."
    )

# ---------- Вкладка 2 ----------
with tab2:
    filtered = df
    if stations_choice == "1-10":
        filtered = filtered[filtered["Number of Stations"].between(1, 10)]
    elif stations_choice == "11-30":
        filtered = filtered[filtered["Number of Stations"].between(11, 30)]
    elif stations_choice == "31 і більше":
        filtered = filtered[filtered["Number of Stations"] >= 31]

    if region_choice != "Весь світ":
        filtered = filtered[filtered["Region"] == region_choice]

    st.write(
        f"Фільтри: станцій «{stations_choice}», частина світу «{region_choice}». "
        f"Знайдено залізниць: {len(filtered)}."
    )

    if filtered.empty:
        st.info("За цими фільтрами залізниць немає.")
    else:
        headers = [
            "Назва залізниці",
            "Країна та місто",
            "Протяжність, милі (км)",
            "Вартість, млн £ (з поправкою на інфляцію)",
        ]
        for col, text in zip(st.columns(4), headers):
            col.markdown(f"**{text}**")

        for _, row in filtered.iterrows():
            c1, c2, c3, c4 = st.columns(4)
            c1.write(row["Project title"])
            c2.write(f"{row['Country']}, {row['City']}")
            miles = row["Length (Miles)"]
            c3.write(f"{miles:.2f} ({miles * 1.609:.2f})".replace(".", ","))
            c4.write(f"{row['CPI adjusted (mil GBP)']:,}".replace(",", " "))
