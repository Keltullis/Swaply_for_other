"""
AI-утилиты для автозаполнения формы объявления.
- Удаление фона (rembg)
- Определение доминантных цветов (Pillow + KMeans)
- Автоопределение категории (MobileNet / TFLite)

Все модели работают локально на CPU, без внешних API.

pip install rembg pillow scikit-learn onnxruntime numpy
"""

import io
import logging
from PIL import Image
import numpy as np

logger = logging.getLogger(__name__)


# ============================================================
# 1. Удаление фона (rembg)
# ============================================================

def remove_background(image_file):
    """
    Удаляет фон с изображения и возвращает PNG-байты с прозрачным/белым фоном.
    
    Args:
        image_file: Django UploadedFile или file-like объект
        
    Returns:
        bytes: PNG-байты изображения без фона (на белом фоне), или None при ошибке
    """
    try:
        from rembg import remove
        
        input_bytes = image_file.read()
        if hasattr(image_file, 'seek'):
            image_file.seek(0)
        
        # Удаляем фон
        output_bytes = remove(input_bytes)
        
        # Конвертируем прозрачный фон в белый (для JPEG-совместимости)
        img = Image.open(io.BytesIO(output_bytes)).convert("RGBA")
        white_bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        white_bg.paste(img, mask=img.split()[3])  # paste using alpha channel
        
        # Конвертируем в RGB и сохраняем как JPEG
        final = white_bg.convert("RGB")
        buf = io.BytesIO()
        final.save(buf, format="JPEG", quality=90, optimize=True)
        buf.seek(0)
        return buf.getvalue()
        
    except ImportError:
        logger.warning("rembg не установлен. pip install rembg onnxruntime")
        return None
    except Exception as e:
        logger.error(f"Ошибка удаления фона: {e}")
        return None


# ============================================================
# 2. Извлечение доминантного цвета
# ============================================================

# Маппинг RGB -> русское название цвета
COLOR_MAP_RU = {
    'черный':    (0, 0, 0),
    'белый':     (255, 255, 255),
    'серый':     (128, 128, 128),
    'красный':   (255, 0, 0),
    'зеленый':   (0, 128, 0),
    'синий':     (0, 0, 255),
    'голубой':   (0, 191, 255),
    'желтый':    (255, 255, 0),
    'оранжевый': (255, 165, 0),
    'розовый':   (255, 105, 180),
    'фиолетовый':(128, 0, 128),
    'коричневый':(139, 69, 19),
    'бежевый':   (245, 222, 179),
    'бордовый':  (128, 0, 32),
    'хаки':      (189, 183, 107),
    'мятный':    (152, 255, 152),
    'бирюзовый': (0, 206, 209),
    'золотой':   (255, 215, 0),
    'серебристый':(192, 192, 192),
}


def _closest_color_name(rgb):
    """Находит ближайший цвет из словаря по евклидову расстоянию."""
    min_dist = float('inf')
    closest = 'неизвестный'
    r, g, b = rgb
    
    for name, (cr, cg, cb) in COLOR_MAP_RU.items():
        dist = (r - cr)**2 + (g - cg)**2 + (b - cb)**2
        if dist < min_dist:
            min_dist = dist
            closest = name
    
    return closest


def extract_dominant_color(image_file, n_colors=3):
    """
    Извлекает доминантные цвета из изображения.
    Возвращает строку с названием основного цвета на русском.
    
    Args:
        image_file: Django UploadedFile или file-like объект
        n_colors: кол-во кластеров для KMeans
        
    Returns:
        str: название цвета на русском, например "черный" или "синий"
    """
    try:
        from sklearn.cluster import KMeans
        
        img_bytes = image_file.read()
        if hasattr(image_file, 'seek'):
            image_file.seek(0)
        
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        # Уменьшаем для скорости
        img = img.resize((100, 100))
        
        pixels = np.array(img).reshape(-1, 3)
        
        # Убираем пиксели, близкие к белому/серому фону (если фон был удалён)
        # Оставляем только пиксели, где цветовая насыщенность > порога
        mask = ~(
            (pixels[:, 0] > 230) & (pixels[:, 1] > 230) & (pixels[:, 2] > 230)
        )
        filtered = pixels[mask]
        
        if len(filtered) < 50:
            # Слишком мало цветных пикселей, используем все
            filtered = pixels
        
        kmeans = KMeans(n_clusters=min(n_colors, len(filtered)), random_state=42, n_init=10)
        kmeans.fit(filtered)
        
        # Находим самый большой кластер
        labels, counts = np.unique(kmeans.labels_, return_counts=True)
        dominant_idx = labels[np.argmax(counts)]
        dominant_rgb = kmeans.cluster_centers_[dominant_idx].astype(int)
        
        color_name = _closest_color_name(tuple(dominant_rgb))
        return color_name
        
    except ImportError:
        logger.warning("scikit-learn не установлен. pip install scikit-learn")
        return ""
    except Exception as e:
        logger.error(f"Ошибка извлечения цвета: {e}")
        return ""


# ============================================================
# 3. Автоопределение категории по фото
# ============================================================

# Маппинг ImageNet-классов в slug категории
# Ключевые слова из ImageNet-label -> ваш slug категории
CATEGORY_KEYWORDS = {
    'odezhda': [
        'jersey', 'suit', 'jean', 'shirt', 'coat', 'dress', 'sweater',
        'sock', 'bib', 'jacket', 'cardigan', 'hoodie', 'cloak', 'poncho',
        'bikini', 'swimming', 'miniskirt', 'overskirt', 'sarong',
        'trench_coat', 'fur_coat', 'lab_coat', 'pajama', 'kimono',
        'vestment', 'stole', 'feather_boa', 'maillot', 'tank_suit',
        'sweatshirt', 'tshirt', 't-shirt', 'polo', 'uniform',
        'gown', 'robe', 'apron', 'tie', 'bow_tie', 'brassiere',
        'running_shoe', 'shoe', 'sandal', 'boot', 'sneaker', 'clog',
        'loafer', 'slipper', 'cowboy_boot',
        'hat', 'cap', 'bonnet', 'sombrero', 'beanie',
        'scarf', 'glove', 'mitten', 'belt', 'buckle',
        'sunglasses', 'sunglass',
        'backpack', 'bag', 'handbag', 'purse', 'wallet', 'clutch',
        'umbrella',
    ],
    'elektronika': [
        'laptop', 'notebook', 'computer', 'keyboard', 'mouse', 'monitor',
        'screen', 'desktop', 'printer', 'scanner', 'speaker', 'microphone',
        'headphone', 'earphone', 'ipod', 'cellphone', 'cell_phone',
        'phone', 'smartphone', 'remote_control', 'television', 'tv',
        'camera', 'projector', 'modem', 'router', 'hard_disc', 'disk',
        'cd_player', 'tape_player', 'cassette', 'radio', 'digital_watch',
        'digital_clock', 'joystick', 'gamepad', 'console', 'switch',
        'charger', 'adapter', 'cable', 'usb', 'flash_drive', 'power_bank',
        'tablet', 'ipad', 'kindle', 'calculator',
    ],
    'dlya-doma': [
        'pillow', 'quilt', 'blanket', 'towel', 'sheet', 'curtain',
        'lamp', 'chandelier', 'candle', 'vase', 'pot', 'pan', 'kettle',
        'teapot', 'cup', 'mug', 'plate', 'bowl', 'fork', 'knife', 'spoon',
        'spatula', 'ladle', 'crock_pot', 'wok', 'frying_pan',
        'iron', 'vacuum', 'washer', 'dryer', 'refrigerator', 'microwave',
        'toaster', 'oven', 'stove', 'dishwasher', 'blender', 'mixer',
        'clock', 'alarm_clock', 'wall_clock', 'mirror', 'picture_frame',
        'doormat', 'rug', 'carpet', 'soap_dispenser', 'toilet_tissue',
        'hair_dryer', 'electric_fan', 'space_heater', 'radiator',
        'trash_can', 'bucket', 'basket', 'hamper',
    ],
    'dlya-uchyoby': [
        'book', 'notebook', 'pen', 'pencil', 'eraser', 'ruler', 'compass',
        'scissors', 'stapler', 'paper_clip', 'binder', 'folder', 'backpack',
        'marker', 'highlighter', 'textbook', 'dictionary', 'globe',
        'desk', 'chair', 'bookshelf', 'whiteboard', 'chalkboard',
        'pencil_case', 'calculator', 'protractor', 'glue',
        'envelope', 'paper', 'sticky_note', 'tape',
        'magnifying_glass', 'microscope',
    ],
    'hobbi': [
        'guitar', 'piano', 'violin', 'drum', 'flute', 'harmonica',
        'saxophone', 'trumpet', 'trombone', 'accordion', 'banjo',
        'ball', 'soccer_ball', 'basketball', 'tennis_ball', 'volleyball',
        'baseball', 'golf_ball', 'ping_pong', 'badminton', 'shuttlecock',
        'racket', 'skateboard', 'surfboard', 'snowboard', 'ski',
        'bicycle', 'bike', 'roller', 'scooter',
        'puzzle', 'chess', 'board_game', 'card', 'dice',
        'paintbrush', 'easel', 'palette', 'canvas', 'clay', 'yarn',
        'needle', 'thread', 'crochet', 'knitting',
        'fishing_rod', 'reel', 'tent', 'sleeping_bag', 'binoculars',
        'dumbbell', 'barbell', 'weight', 'yoga_mat', 'jump_rope',
    ],
}


def classify_category(image_file):
    """
    Определяет категорию товара по фото, используя MobileNetV2 (ONNX) или
    упрощённый подход через Pillow.
    
    Args:
        image_file: Django UploadedFile или file-like объект
        
    Returns:
        str: slug категории ('odezhda', 'elektronika', etc.) или ''
    """
    try:
        return _classify_with_mobilenet(image_file)
    except Exception as e:
        logger.error(f"Ошибка классификации: {e}")
        return ''


def _classify_with_mobilenet(image_file):
    """
    Классификация через предобученную MobileNetV2 из torchvision или
    через tensorflow/keras (в зависимости от того, что установлено).
    """
    img_bytes = image_file.read()
    if hasattr(image_file, 'seek'):
        image_file.seek(0)
    
    # Пробуем PyTorch (torchvision)
    try:
        return _classify_torch(img_bytes)
    except ImportError:
        pass
    
    # Пробуем TensorFlow/Keras
    try:
        return _classify_tf(img_bytes)
    except ImportError:
        pass
    
    logger.warning(
        "Для автоклассификации нужен PyTorch (pip install torch torchvision) "
        "или TensorFlow (pip install tensorflow)."
    )
    return ''


def _classify_torch(img_bytes):
    """Классификация через torchvision MobileNetV2."""
    import torch
    from torchvision import models, transforms
    
    model = models.mobilenet_v2(pretrained=True)
    model.eval()
    
    preprocess = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406],
                             std=[0.229, 0.224, 0.225]),
    ])
    
    img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
    tensor = preprocess(img).unsqueeze(0)
    
    with torch.no_grad():
        outputs = model(tensor)
    
    # Получаем top-5 предсказаний
    probabilities = torch.nn.functional.softmax(outputs[0], dim=0)
    top5_prob, top5_idx = torch.topk(probabilities, 5)
    
    # Загружаем ImageNet-лейблы
    labels = _get_imagenet_labels()
    
    top_labels = []
    for idx in top5_idx:
        label = labels[idx.item()] if idx.item() < len(labels) else ''
        top_labels.append(label.lower())
    
    return _match_category(top_labels)


def _classify_tf(img_bytes):
    """Классификация через TensorFlow MobileNetV2."""
    import tensorflow as tf
    
    img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
    img = img.resize((224, 224))
    img_array = np.array(img, dtype=np.float32)
    img_array = np.expand_dims(img_array, axis=0)
    img_array = tf.keras.applications.mobilenet_v2.preprocess_input(img_array)
    
    model = tf.keras.applications.MobileNetV2(weights='imagenet')
    predictions = model.predict(img_array, verbose=0)
    decoded = tf.keras.applications.mobilenet_v2.decode_predictions(predictions, top=5)[0]
    
    top_labels = [label.lower() for (_, label, _) in decoded]
    return _match_category(top_labels)


def _match_category(top_labels):
    """
    Сопоставляет предсказанные ImageNet-лейблы с категориями проекта.
    
    Args:
        top_labels: список строк -- top-N лейблов из ImageNet
        
    Returns:
        str: slug категории или ''
    """
    scores = {slug: 0 for slug in CATEGORY_KEYWORDS}
    
    for label in top_labels:
        # label может быть вида "running_shoe" или "t-shirt, tee shirt"
        label_words = label.replace(',', ' ').replace('-', '_').split()
        
        for slug, keywords in CATEGORY_KEYWORDS.items():
            for keyword in keywords:
                for word in label_words:
                    if keyword in word or word in keyword:
                        scores[slug] += 1
                        break
    
    best_slug = max(scores, key=scores.get)
    
    if scores[best_slug] > 0:
        return best_slug
    
    # Не удалось уверенно определить
    return ''


def _get_imagenet_labels():
    """
    Возвращает список ImageNet-лейблов.
    Пытается загрузить из файла, если нет -- возвращает пустой список.
    """
    import os
    
    labels_path = os.path.join(os.path.dirname(__file__), 'imagenet_labels.txt')
    
    if os.path.exists(labels_path):
        with open(labels_path, 'r') as f:
            return [line.strip() for line in f.readlines()]
    
    # Попробуем загрузить через torchvision
    try:
        from torchvision.models import MobileNet_V2_Weights
        weights = MobileNet_V2_Weights.DEFAULT
        return weights.meta["categories"]
    except Exception:
        pass
    
    return []


# ============================================================
# 4. Комплексный анализ изображения
# ============================================================

def analyze_image(image_file):
    """
    Комплексный анализ загруженного изображения.
    Возвращает словарь с результатами:
    {
        'category_slug': 'odezhda',
        'color': 'черный',
        'image_cleaned': b'...' (PNG-байты без фона) или None,
    }
    """
    result = {
        'category_slug': '',
        'color': '',
        'image_cleaned': None,
    }
    
    # 1. Определяем категорию
    result['category_slug'] = classify_category(image_file)
    
    # 2. Удаляем фон
    result['image_cleaned'] = remove_background(image_file)
    
    # 3. Если фон удалён -- определяем цвет по чистому изображению
    if result['image_cleaned']:
        clean_buf = io.BytesIO(result['image_cleaned'])
        result['color'] = extract_dominant_color(clean_buf)
    else:
        # Определяем цвет по оригиналу
        result['color'] = extract_dominant_color(image_file)
    
    return result
