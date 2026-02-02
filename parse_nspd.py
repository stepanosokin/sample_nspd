import requests
from urllib.parse import quote
import brotli
import json


def parse_nspd(cad_num: str, strict: bool = False):
    # Запрашиваем данные по кадастровому номеру из API НСПД.
    # Ожидается, что API вернёт GeoJSON-подобную структуру в поле `data`.
    empty_result = {
        'type': 'FeatureCollection',
        'features': []
    }
    with requests.Session() as s:
        # Создаём HTTP-сессию, чтобы переиспользовать соединение и заголовки.
        headers = {
        # Заголовки имитируют запрос из браузера (как на сайте nspd.gov.ru),
        # это иногда требуется для корректного ответа API.
        "accept": "*/*",
        "accept-encoding": "gzip, deflate, br, zstd",
        "accept-language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7,en-GB;q=0.6",
        "cookie": "_ym_uid=1770040223542243706; _ym_d=1770040223; _ym_isad=2; _ym_visorc=w",
        "dnt": "1",
        "priority": "u=1, i",
        "referer": "https://nspd.gov.ru/map?thematic=PKK&is_copy_url=true&zoom=5&coordinate_x=7804891.637510094&coordinate_y=8181287.398947453&theme_id=1&baseLayerId=235",
        "sec-ch-ua":  '"Not(A:Brand";v="8", "Chromium";v="144", "Google Chrome";v="144"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"', 
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36"
        }
        params = {
            # Параметры запроса передаются через `params=`, requests сам выполнит URL-encoding.
            'thematicSearchId': '1',
            # 'query': quote(cad_num, safe="")
            'query': cad_num
        }
        # Выполняем GET-запрос к поисковому API.
        # verify=False отключает проверку TLS-сертификата (не рекомендуется в проде).
        try:
            result = s.get('https://nspd.gov.ru/api/geoportal/v2/search/geoportal', 
                           headers=headers,
                           params=params,
                           verify=False,
                           timeout=30)
            result.raise_for_status()
        except requests.RequestException as e:
            if strict:
                raise
            print(f"Request failed for cad_num={cad_num}: {e}")
            return empty_result
    
    # Извлекаем полезную нагрузку (GeoJSON) из ответа API.
    try:
        payload = result.json()
    except ValueError as e:
        if strict:
            raise
        print(f"Failed to decode JSON for cad_num={cad_num}: {e}")
        return empty_result

    data = payload.get('data') if isinstance(payload, dict) else None
    if not data:
        return empty_result

    return data
    pass

cad_nums = ['50:23:0030142:19', '50:23:0030142:20']

# Создаём «контейнер» для объединённого GeoJSON: один FeatureCollection на все кадастровые номера.
merged = {
    'type': 'FeatureCollection',
    'features': []
}

for cad_num in cad_nums:
    # Делаем запрос по очередному кадастровому номеру.
    result = parse_nspd(cad_num)
    # Нормализуем ответ в список `features` и добавляем в общий набор.
    if isinstance(result, dict) and result.get('type') == 'FeatureCollection':
        # Если API вернул FeatureCollection — забираем массив features.
        merged['features'].extend(result.get('features', []))
    elif isinstance(result, dict) and result.get('type') == 'Feature':
        # Если API вернул одну Feature — добавляем её как элемент коллекции.
        merged['features'].append(result)
    elif isinstance(result, list):
        # Если API вернул список (например, уже список features) — добавляем элементы.
        merged['features'].extend(result)
    else:
        # Если структура неожиданная — падаем с понятной ошибкой для отладки.
        raise ValueError(f"Unexpected GeoJSON structure for cad_num={cad_num}: {type(result)}")

# Имя выходного файла с объединённым GeoJSON.
output_path = 'merged.geojson'
# Сохраняем результат на диск в формате JSON.
# ensure_ascii=False нужен, чтобы русские символы не превращались в \uXXXX.
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(merged, f, ensure_ascii=False)

# Печатаем итоговую статистику: сколько объектов (features) получилось.
print(f"Saved {len(merged['features'])} features to {output_path}")