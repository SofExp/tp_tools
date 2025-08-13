import json
import logging
import ssl
import aiohttp
import asyncio
import aiofiles
import os
from aiohttp import ClientTimeout

# Константы
TOKEN_ENDPOINT = "/gettoken"
DEVICE_ENDPOINT = "/userapi/get/userdevices"
PASSRESET_ENDPOINT = "/devices/resetpassword/device"

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(".//logs//agserv.log", encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

async def load_settings():
    """Загрузка настроек из файла settings.json"""
    if not os.path.exists("settings.json"):
        raise FileNotFoundError("Файл настроек settings.json не найден")
    
    try:
        async with aiofiles.open("settings.json", "r") as file:
            content = await file.read()
            return json.loads(content)
    except Exception as e:
        raise Exception(f"Ошибка загрузки настроек: {str(e)}")

async def get_token(session, settings):
    """Получение токена авторизации"""
    url = settings["base_url"] + TOKEN_ENDPOINT
    auth = aiohttp.BasicAuth(settings["client_id"], settings["client_secret"])
    
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Cache-Control": "no-cache",
        "Accept": "*/*",
        "Connection": "keep-alive",
        "User-Agent": "AGClient/1.0"
    }
    
    data = {
        "grant_type": "client_credentials",
        "client_id": settings["client_id"],
        "client_secret": settings["client_secret"]
    }
    
    try:
        async with session.post(
            url,
            data=data,
            headers=headers,
            auth=auth,
            timeout=ClientTimeout(total=30)
        ) as response:
            response.raise_for_status()
            data = await response.json()
            logger.info("Токен успешно получен")
            return data["access_token"]
    except Exception as e:
        logger.error(f"Ошибка получения токена: {str(e)}")
        raise

async def save_active_device_ids(data):
    """Сохраняет уникальные device_id с service_state=1"""
    active_devices = set()
    
    for obj in data.get("objects", []):
        for device in obj.get("devices", []):
            if device.get("service_state") == 1 and device.get("device_id") != 0:
                active_devices.add(str(device["device_id"]))
    
    if active_devices:
        async with aiofiles.open("active_devices_AGSERV.txt", "w", encoding='utf-8') as f:
            await f.write('\n'.join(sorted(active_devices)) + '\n')
        logger.info(
            f"Найдено {len(active_devices)} активных устройств на сервере AGSERV"
        )
    else:
        logger.info("Активных устройств не найдено")
    
    return active_devices

async def get_user_devices(session, settings, token):
    """Получение списка устройств пользователя"""
    url = settings["base_url"] + DEVICE_ENDPOINT
    headers = {
        "Authorization": f"token {token}",
        "Content-Type": "application/json"
    }
    
    data = {
        "objects": [
            {
                "object_name": settings["client_id"],
                "object_type": 0,
                "recursive": True
            }
        ]
    }
    
    try:
        async with session.post(
            url,
            json=data,
            headers=headers,
            timeout=ClientTimeout(total=30)
        ) as response:
            response.raise_for_status()
            response_data = await response.json()
            
            # Сохраняем полный ответ
            async with aiofiles.open("response_AGSERV_BK_on.json", "w", encoding='utf-8') as f:
                await f.write(
                    json.dumps(response_data, ensure_ascii=False, indent=4)
                )
            
            # Сохраняем активные device_id
            await save_active_device_ids(response_data)
            
    except Exception as e:
        logger.error(f"Ошибка получения данных устройств: {str(e)}")
        raise
    
async def reset_pass_device(session, settings, token, num_device):
    """Получение списка устройств пользователя"""
    url = settings["base_url"] + PASSRESET_ENDPOINT
    headers = {
        "Authorization": f"token {token}",
        "Content-Type": "application/json"
    }
    
    data = {
        "devices": [
            {
                "device_id": num_device,
                "permanent": True
            }
        ]
    }
    logger.info(f"Отправка запроса сброса пароля для device_id={num_device}")
    
    try:
        async with session.post(
            url,
            json=data,
            headers=headers,
            timeout=ClientTimeout(total=30)
        ) as response:
            response.raise_for_status()
            response_data = await response.json()
            
            if response_data.get('devices') and response_data['devices'][0].get('result') == 'ok':
                logger.info(f"Пароль для прибора {num_device} успешно сброшен")
                return True, response_data
            else:
                result = response_data.get('devices')[0].get('result') if response_data.get('devices') else 'unknown'
                logger.error(f"Ошибка сброса пароля для прибора {num_device}: {result}")
                return False, response_data
            
    except Exception as e:
        logger.error(f"Ошибка при сбросе пароля устройств: {str(e)}")
        raise

async def main_async():
    try:
        logger.info("Начало выполнения скрипта")
        settings = await load_settings()
        ag_settings = settings["AG"]
        
        # Создаем SSL контекст
        # Создаем нестандартный SSL контекст
        ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        ssl_context.set_ciphers('DEFAULT@SECLEVEL=1')
        
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        
        async with aiohttp.ClientSession(connector=connector) as session:
            logger.info("Получение токена...")
            token = await get_token(session, ag_settings)
            
            logger.info(f"Токен {token[0:10]}...)")
            
            await reset_pass_device(session, ag_settings, token, 3103140)
            
    except Exception as e:
        logger.exception("Критическая ошибка в main_async:")
        raise

def main():
    """Обёртка для запуска асинхронных функций"""
    asyncio.run(main_async())


