import aiohttp
from aiohttp import web
import asyncio
import logging
import ssl
from agserv import reset_pass_device, load_settings, get_token

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(".//logs//web_server.log", encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

async def handle_index(request):
    """Обработчик главной страницы"""
    return web.FileResponse('./templates/index.html')

async def handle_reset(request):
    """Обработчик сброса пароля"""
    data = await request.json()
    device_id = int(data['deviceId'])
    
    # Загружаем настройки
    settings = await load_settings()
    web_settings = settings.get("WEB", {})
    ag_settings = settings.get("AG")
    
    if not ag_settings:
        return web.json_response({
            "success": False,
            "message": "Настройки AG не найдены в settings.json"
        }, status=500)
    
    # Создаем SSL контекст
    ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    ssl_context.set_ciphers('DEFAULT@SECLEVEL=1')
    
    connector = aiohttp.TCPConnector(ssl=ssl_context)
    
    async with aiohttp.ClientSession(connector=connector) as session:
        try:
            # Получаем токен
            token = await get_token(session, ag_settings)
            
            # Сбрасываем пароль
            success, result_data = await reset_pass_device(session, ag_settings, token, device_id)
            logger.info(f"Результат сброса: {success}, ответ сервера: {result_data}")
            
            if success:
                return web.json_response({
                    "success": True,
                    "message": f"Пароль для прибора {device_id} успешно сброшен"
                })
            else:
                # Извлекаем сообщение об ошибке из ответа сервера AG
                error_msg = result_data.get('devices')[0].get('result') if result_data.get('devices') else 'Неизвестная ошибка'
                return web.json_response({
                    "success": False,
                    "message": f"Ошибка сброса пароля: {error_msg}"
                }, status=500)
        except Exception as e:
            logger.error(f"Ошибка сброса пароля: {str(e)}")
            return web.json_response({
                "success": False,
                "message": f"Ошибка: {str(e)}"
            }, status=500)


def run_web_server():
    """Запуск веб-сервера"""
    app = web.Application()
    app.router.add_get('/', handle_index)
    app.router.add_post('/reset', handle_reset)
    
    settings = asyncio.run(load_settings())
    web_settings = settings.get("WEB", {})
    
    web.run_app(
        app, 
        host=web_settings.get("adr", "0.0.0.0"), 
        port=int(web_settings.get("port", 7000))
    )

if __name__ == "__main__":
    run_web_server()