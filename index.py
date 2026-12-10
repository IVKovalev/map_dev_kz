import sys
from html import escape

import pandas as pd
from folium import Element, GeoJson, Icon, LayerControl, Map, Marker, Popup
from folium.plugins import FeatureGroupSubGroup, Fullscreen, MarkerCluster

EXCEL_FILE = 'География_устройства.xlsx'
GEOJSON_FILE = 'map.geojson'
OUTPUT_FILE = 'map.html'
TITLE = 'Банкоматы и терминалы в Казахстане'

REQUIRED_COLUMNS = ['Устройство', 'Город', 'Адрес', 'Режим работы', 'Широта', 'Долгота']

# Цвет и иконка метки для каждого типа устройства
DEVICE_STYLES = {
    'Банкомат': {'color': 'blue', 'icon': 'credit-card'},
    'Терминал': {'color': 'green', 'icon': 'cash-register'},
}
DEFAULT_STYLE = {'color': 'gray', 'icon': 'circle-info'}

# Цвета кнопок folium (Icon color) в HEX для легенды
LEGEND_COLORS = {'blue': '#38aadd', 'green': '#72b026', 'gray': '#575757'}


def load_devices(path=EXCEL_FILE):
    df = pd.read_excel(path)
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f'В файле {path} нет столбцов: {", ".join(missing)}')

    # Строки без координат на карту не попадут, но о них лучше знать
    no_coords = df['Широта'].isna() | df['Долгота'].isna()
    if no_coords.any():
        print(f'Пропущено строк без координат: {no_coords.sum()}', file=sys.stderr)
    return df[~no_coords].fillna('')


def popup_html(device):
    return (
        f"<b>{escape(str(device['Устройство']))}</b><br>"
        f"{escape(str(device['Адрес']))}<br>"
        f"{escape(str(device['Режим работы']))}"
    )


def legend_html(df):
    """Заголовок и счётчик устройств в левом нижнем углу карты."""
    rows = ''.join(
        f'<div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
        f'background:{LEGEND_COLORS[DEVICE_STYLES.get(name, DEFAULT_STYLE)["color"]]};'
        f'margin-right:6px"></span>{escape(str(name))}: <b>{count}</b></div>'
        for name, count in df['Устройство'].value_counts().items()
    )
    return (
        '<div style="position:fixed;bottom:24px;left:12px;z-index:1000;background:white;'
        'padding:10px 14px;border-radius:6px;box-shadow:0 1px 5px rgba(0,0,0,.4);'
        'font:14px/1.5 sans-serif">'
        f'<div style="font-size:16px;font-weight:bold;margin-bottom:4px">{escape(TITLE)}</div>'
        f'{rows}<div>Всего: <b>{len(df)}</b> в {df["Город"].nunique()} городах</div></div>'
    )


def build_map(df=None):
    if df is None:
        df = load_devices()

    # Подложка CARTO: тайлы OpenStreetMap отвечают 403, если map.html открыт как локальный файл
    m = Map(
        location=[df['Широта'].mean(), df['Долгота'].mean()],
        zoom_start=5,
        tiles='CartoDB positron',
    )
    m.get_root().title = TITLE

    # Граница Казахстана: контур с почти прозрачной заливкой
    GeoJson(
        GEOJSON_FILE,
        name='Граница Казахстана',
        style_function=lambda _: {'color': '#3388ff', 'weight': 2, 'fillOpacity': 0.05},
    ).add_to(m)

    # Один общий кластер и внутри него слой для каждого типа устройства:
    # типы можно включать и выключать, а кластеры остаются общими
    cluster = MarkerCluster(control=False).add_to(m)
    layers = {
        name: FeatureGroupSubGroup(cluster, name=name).add_to(m)
        for name in df['Устройство'].unique()
    }

    for device in df.to_dict('records'):
        style = DEVICE_STYLES.get(device['Устройство'], DEFAULT_STYLE)
        Marker(
            [device['Широта'], device['Долгота']],
            popup=Popup(popup_html(device), max_width=300),
            tooltip=f"{device['Устройство']}, {device['Город']}",
            icon=Icon(color=style['color'], icon=style['icon'], prefix='fa'),
        ).add_to(layers[device['Устройство']])

    LayerControl(collapsed=False).add_to(m)
    # Кнопка полноэкранного режима — удобно для показа на презентации
    Fullscreen(title='На весь экран', title_cancel='Выйти из полноэкранного режима').add_to(m)
    m.get_root().html.add_child(Element(legend_html(df)))

    m.fit_bounds([
        [df['Широта'].min(), df['Долгота'].min()],
        [df['Широта'].max(), df['Долгота'].max()],
    ])
    return m


if __name__ == '__main__':
    # Путь к HTML можно передать аргументом: python index.py site/index.html
    output = sys.argv[1] if len(sys.argv) > 1 else OUTPUT_FILE
    build_map().save(output)
    print(f'Карта сохранена в {output}')
