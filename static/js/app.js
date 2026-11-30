function switchTab(tabName) {
    const contentActive = document.getElementById('content-active');
    if (!contentActive) return;
    const contentPending = document.getElementById('content-pending');
    const contentInactive = document.getElementById('content-inactive');
    const btnActive = document.getElementById('btn-tab-active');
    const btnPending = document.getElementById('btn-tab-pending');
    const btnInactive = document.getElementById('btn-tab-inactive');

    if (contentActive) contentActive.classList.add('hidden');
    if (contentPending) contentPending.classList.add('hidden');
    if (contentInactive) contentInactive.classList.add('hidden');

    if (btnActive) { btnActive.classList.remove('text-[#D2C4B3]', 'border-[#D2C4B3]'); btnActive.classList.add('text-gray-400', 'border-transparent'); }
    if (btnPending) { btnPending.classList.remove('text-[#D2C4B3]', 'border-[#D2C4B3]'); btnPending.classList.add('text-gray-400', 'border-transparent'); }
    if (btnInactive) { btnInactive.classList.remove('text-[#D2C4B3]', 'border-[#D2C4B3]'); btnInactive.classList.add('text-gray-400', 'border-transparent'); }

    const targetContent = document.getElementById('content-' + tabName);
    if (targetContent) targetContent.classList.remove('hidden');
    
    const targetBtn = document.getElementById('btn-tab-' + tabName);
    if (targetBtn) { targetBtn.classList.remove('text-gray-400', 'border-transparent'); targetBtn.classList.add('text-[#D2C4B3]', 'border-[#D2C4B3]'); }
    
    sessionStorage.setItem('myListingsTab', tabName);
}

var selectedFiles = [];
function handleMainImageUpload(input) {
    if (!input.files || !input.files[0]) return;
    const placeholder = document.getElementById('main-image-placeholder');
    const preview = document.getElementById('main-image-preview');
    if(placeholder) placeholder.classList.add('hidden');
    const reader = new FileReader();
    reader.onload = function(e) {
        const img = document.getElementById('main-image-preview-img');
        if(img) img.src = e.target.result;
        if(preview) preview.classList.remove('hidden');
    };
    reader.readAsDataURL(input.files[0]);
}

function resetMainImage() {
    const input = document.getElementById('main-image-input');
    if(input) input.value = '';
    const preview = document.getElementById('main-image-preview');
    if(preview) preview.classList.add('hidden');
    const placeholder = document.getElementById('main-image-placeholder');
    if(placeholder) placeholder.classList.remove('hidden');
}

function handleCategoryChange(categoryId) {
    const select = document.getElementById('category-select');
    if(!select) return;
    const selectedText = select.options[select.selectedIndex]?.textContent?.toLowerCase().trim() || '';
    const isClothing = selectedText.includes('одежда') || selectedText.includes('odezhda');
    const isShoes = selectedText.includes('обувь') || selectedText.includes('obuv');
    
    const clothingBlock = document.getElementById('clothing-sizes-block');
    const shoesBlock = document.getElementById('shoes-sizes-block');
    const subcategorySection = document.getElementById('subcategory-section');
    
    if(clothingBlock) clothingBlock.classList.add('hidden');
    if(shoesBlock) shoesBlock.classList.add('hidden');
    if(subcategorySection) subcategorySection.classList.add('hidden');
    
    if (isClothing) {
        if(clothingBlock) clothingBlock.classList.remove('hidden');
        if(subcategorySection) subcategorySection.classList.remove('hidden');
        updateSubcategoryOptions('clothing');
    } else if (isShoes) {
        if(shoesBlock) shoesBlock.classList.remove('hidden');
        if(subcategorySection) subcategorySection.classList.remove('hidden');
        updateSubcategoryOptions('shoes');
    }
}

function updateSubcategoryOptions(type) {
    const select = document.getElementById('sub-category-select');
    if(!select) return;
    select.innerHTML = '<option value="">Выберите подкатегорию</option>';
    const options = type === 'clothing' ? [
        {value: 't_shirt', label: 'Футболка / Майка'}, {value: 'shirt', label: 'Рубашка'}, {value: 'blouse', label: 'Блузка'}, {value: 'polo', label: 'Поло'}, {value: 'turtleneck', label: 'Водолазка'}, {value: 'sweatshirt', label: 'Свитшот'}, {value: 'longsleeve', label: 'Лонгслив'}, {value: 'top', label: 'Топ'}, {value: 'crop_top', label: 'Кроп-топ'}, {value: 'bodysuit', label: 'Боди'}, {value: 'jacket', label: 'Куртка'}, {value: 'blazer', label: 'Пиджак / Блейзер'}, {value: 'suit_jacket', label: 'Пиджак костюмный'}, {value: 'sports_jacket', label: 'Спортивная куртка'}, {value: 'denim_jacket', label: 'Джинсовка'}, {value: 'leather_jacket', label: 'Кожаная куртка'}, {value: 'bomber', label: 'Бомбер'}, {value: 'vest', label: 'Жилет'}, {value: 'coat', label: 'Пальто'}, {value: 'winter_coat', label: 'Зимнее пальто'}, {value: 'trench_coat', label: 'Тренч'}, {value: 'down_jacket', label: 'Пуховик'}, {value: 'parka', label: 'Парка'}, {value: 'raincoat', label: 'Дождевик'}, {value: 'dress', label: 'Платье'}, {value: 'evening_dress', label: 'Вечернее платье'}, {value: 'summer_dress', label: 'Летнее платье'}, {value: 'knit_dress', label: 'Вязаное платье'}, {value: 'shirt_dress', label: 'Платье-рубашка'}, {value: 'jeans', label: 'Джинсы'}, {value: 'trousers', label: 'Брюки'}, {value: 'chinos', label: 'Чиносы'}, {value: 'leggings', label: 'Леггинсы'}, {value: 'joggers', label: 'Джоггеры'}, {value: 'cargo_pants', label: 'Карго'}, {value: 'sweater', label: 'Свитер'}, {value: 'hoodie', label: 'Худи'}, {value: 'cardigan', label: 'Кардиган'}, {value: 'pullover', label: 'Пуловер'}, {value: 'skirt', label: 'Юбка'}, {value: 'pencil_skirt', label: 'Юбка-карандаш'}, {value: 'pleated_skirt', label: 'Юбка плиссе'}, {value: 'shorts', label: 'Шорты'}, {value: 'bermuda_shorts', label: 'Бермуды'}, {value: 'sportswear', label: 'Спортивная одежда'}, {value: 'sports_bra', label: 'Спортивный бюстгальтер'}, {value: 'swimwear', label: 'Купальник / Плавки'}, {value: 'underwear', label: 'Нижнее белье'}, {value: 'socks', label: 'Носки'}, {value: 'tights', label: 'Колготки'}
    ] : [
        {value: 'sneakers', label: 'Кроссовки'}, {value: 'boots', label: 'Ботинки'}, {value: 'shoes', label: 'Туфли'}, {value: 'sandals', label: 'Сандалии / Босоножки'}, {value: 'winter_boots', label: 'Зимние сапоги'}, {value: 'slippers', label: 'Домашняя обувь'}, {value: 'loafers', label: 'Лоферы'}, {value: 'oxfords', label: 'Оксфорды'}, {value: 'heels', label: 'Туфли на каблуке'}, {value: 'ballet_flats', label: 'Балетки'}, {value: 'mules', label: 'Мюли'}, {value: 'espadrilles', label: 'Эспадрильи'}
    ];
    options.forEach(function(opt) {
        const option = document.createElement('option');
        option.value = opt.value;
        option.textContent = opt.label;
        select.appendChild(option);
    });
}

function toggleNumericSize() {
    const cb = document.getElementById('numeric-size-checkbox');
    const container = document.getElementById('numeric-size-container');
    if (cb.checked) {
        container.classList.remove('hidden');
        document.getElementById('no-size-checkbox').checked = false;
        document.getElementById('custom-size-checkbox').checked = false;
        document.getElementById('custom-size-input-container').classList.add('hidden');
    } else {
        container.classList.add('hidden');
    }
}

function toggleCustomSizeInput() {
    const cb = document.getElementById('custom-size-checkbox');
    const container = document.getElementById('custom-size-input-container');
    if (cb.checked) {
        container.classList.remove('hidden');
        document.getElementById('no-size-checkbox').checked = false;
        document.getElementById('numeric-size-checkbox').checked = false;
        document.getElementById('numeric-size-container').classList.add('hidden');
    } else {
        container.classList.add('hidden');
    }
}

function toggleNoSize() {
    const noSizeCb = document.getElementById('no-size-checkbox');
    if (noSizeCb.checked) {
        document.getElementById('numeric-size-checkbox').checked = false;
        document.getElementById('numeric-size-container').classList.add('hidden');
        document.getElementById('custom-size-checkbox').checked = false;
        document.getElementById('custom-size-input-container').classList.add('hidden');
    }
}

function toggleNoShoeSize() {
    const noSizeCb = document.getElementById('no-shoe-size-checkbox');
    const shoeInput = document.getElementById('shoe-size-input');
    if (noSizeCb.checked) {
        shoeInput.value = '';
        shoeInput.disabled = true;
    } else {
        shoeInput.disabled = false;
    }
}

function addImages(input) {
    const newFiles = Array.from(input.files);
    const countDisplay = document.getElementById('image-count');
    if (selectedFiles.length + newFiles.length > 5) {
        alert('Можно загрузить максимум 5 фотографий.');
        input.value = '';
        return;
    }
    newFiles.forEach(file => { selectedFiles.push(file); });
    input.value = '';
    updateHiddenInput();
    if(countDisplay) countDisplay.textContent = 'Выбрано: ' + selectedFiles.length + ' из 5';
    updatePreview();
}

function updateHiddenInput() {
    const hiddenInput = document.getElementById('additional-images-hidden');
    if(!hiddenInput) return;
    const dataTransfer = new DataTransfer();
    selectedFiles.forEach(file => dataTransfer.items.add(file));
    hiddenInput.files = dataTransfer.files;
}

function updatePreview() {
    const container = document.getElementById('images-preview');
    if(!container) return;
    container.innerHTML = '';
    selectedFiles.forEach((file, index) => {
        const div = document.createElement('div');
        div.className = 'relative';
        const reader = new FileReader();
        reader.onload = function(e) {
            div.innerHTML = '<img src="' + e.target.result + '" class="w-full h-20 object-cover rounded border border-[#262626]"><button type="button" onclick="removeImage(' + index + ')" class="absolute -top-2 -right-2 bg-red-600 hover:bg-red-500 text-white rounded-full w-6 h-6 flex items-center justify-center text-xs font-bold">' + String.fromCharCode(215) + '</button>';
            container.appendChild(div);
        };
        reader.readAsDataURL(file);
    });
}

function removeImage(index) {
    selectedFiles.splice(index, 1);
    updateHiddenInput();
    updatePreview();
    const countDisplay = document.getElementById('image-count');
    if(countDisplay) countDisplay.textContent = selectedFiles.length > 0 ? ('Выбрано: ' + selectedFiles.length + ' из 5') : '';
}

function validateSize() {
    const categorySelect = document.getElementById('category-select');
    if(!categorySelect) return true;
    const selectedText = categorySelect.options[categorySelect.selectedIndex]?.textContent?.toLowerCase().trim() || '';
    const isClothing = selectedText.includes('одежда') || selectedText.includes('odezhda');
    const isShoes = selectedText.includes('обувь') || selectedText.includes('obuv');
    
    if (isClothing) {
        const numericCb = document.getElementById('numeric-size-checkbox');
        const customCb = document.getElementById('custom-size-checkbox');
        const noSizeCb = document.getElementById('no-size-checkbox');
        const numericInput = document.getElementById('numeric-size-input');
        const customInput = document.getElementById('custom-size-input');
        const sizeError = document.getElementById('size-error');
        
        const hasNumeric = numericCb && numericCb.checked && numericInput && numericInput.value.trim() !== '';
        const hasCustom = customCb && customCb.checked && customInput && customInput.value.trim() !== '';
        const hasNoSize = noSizeCb && noSizeCb.checked;
        
        if (!hasNumeric && !hasCustom && !hasNoSize) {
            if(sizeError) sizeError.classList.remove('hidden');
            return false;
        }
        if(sizeError) sizeError.classList.add('hidden');
        
        if (hasNumeric) numericInput.name = 'numeric_size';
        if (hasCustom) customInput.name = 'custom_size';
    }
    
    if (isShoes) {
        const shoeInput = document.getElementById('shoe-size-input');
        const noSizeCb = document.getElementById('no-shoe-size-checkbox');
        const shoeError = document.getElementById('shoe-size-error');
        
        const hasShoe = shoeInput && shoeInput.value.trim() !== '';
        const hasNoSize = noSizeCb && noSizeCb.checked;
        
        if (!hasShoe && !hasNoSize) {
            if(shoeError) shoeError.classList.remove('hidden');
            return false;
        }
        if(shoeError) shoeError.classList.add('hidden');
    }
    return true;
}

document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('create-listing-form');
    if (form) {
        form.addEventListener('submit', function(e) {
            if (!validateSize()) e.preventDefault();
        });
    }
    const select = document.getElementById('category-select');
    if (select && select.value) handleCategoryChange(select.value);
});

document.body.addEventListener('htmx:afterSettle', function(event) {
    if (event.detail.target && event.detail.target.id === 'profile-main-content') {
        let savedTab = sessionStorage.getItem('myListingsTab') || 'active';
        switchTab(savedTab);
    }
    if (event.detail.target && event.detail.target.querySelector('#create-listing-form')) {
        const select = document.getElementById('category-select');
        if (select && select.value) handleCategoryChange(select.value);
        const form = document.getElementById('create-listing-form');
        if (form) {
            form.addEventListener('submit', function(e) {
                if (!validateSize()) e.preventDefault();
            });
        }
    }
});
