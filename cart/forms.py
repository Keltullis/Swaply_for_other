from django import forms
from .models import CartItem


class AddToCartForm(forms.Form):
    size_id = forms.IntegerField(required=False)
    quantity = forms.IntegerField(min_value=1, initial=1)


    def __init__(self, *args, product=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.product = product

        if product:
            sizes = product.product_sizes.filter(stock__gt=0)
            if sizes.exists():
                # Только если есть размеры, делаем поле обязательным
                self.fields['size_id'] = forms.ChoiceField(
                    choices=[(ps.id, ps.size.name if ps.size else ps.custom_size) for ps in sizes],
                    required=True,  # Оставляем required=True только здесь
                    initial=sizes.first().id
                )
            # Если размеров нет, поле size_id остаётся required=False
    

class UpdateCartItemForm(forms.ModelForm):
    class Meta:
        model = CartItem
        fields = ['quantity']

    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.product_size:
            self.fields['quantity'].validators.append(
                forms.validators.MaxValueValidator(self.instance.product_size.stock)
            )