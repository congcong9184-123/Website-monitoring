from django import forms
from .models import Website, SensitiveWord, BlackLink
from urllib.parse import urlparse

class WebsiteForm(forms.ModelForm):
    class Meta:
        model = Website
        fields = ['name', 'url', 'cross_domain']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '请输入网站名称'
            }),
            'url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://example.com'
            }),
            'cross_domain': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }
        labels = {
            'name': '网站名称',
            'url': '网站地址',
            'cross_domain': '是否跨域爬取',
        }
        help_texts = {
            'cross_domain': '开启后将爬取所有链接，否则只爬取根域名下的页面',
        }

    def clean_url(self):
        url = self.cleaned_data['url']
        try:
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                raise forms.ValidationError('请输入有效的URL地址')
            return url
        except Exception:
            raise forms.ValidationError('请输入有效的URL地址')

    def save(self, commit=True):
        instance = super().save(commit=False)
        if instance.url:
            parsed = urlparse(instance.url)
            instance.root_domain = parsed.netloc
        if commit:
            instance.save()
        return instance

class SensitiveWordForm(forms.ModelForm):
    class Meta:
        model = SensitiveWord
        fields = ['word', 'risk_level']
        widgets = {
            'word': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '请输入敏感词'
            }),
            'risk_level': forms.Select(attrs={
                'class': 'form-select'
            }),
        }
        labels = {
            'word': '敏感词',
            'risk_level': '风险等级',
        }

    def clean_word(self):
        word = self.cleaned_data['word'].strip()
        if len(word) < 2:
            raise forms.ValidationError('敏感词长度不能少于2个字符')
        if SensitiveWord.objects.filter(word=word).exists():
            raise forms.ValidationError('该敏感词已存在')
        return word

class BatchSensitiveWordForm(forms.Form):
    words = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 10,
            'placeholder': '请输入敏感词，每行一个'
        }),
        label='批量添加敏感词',
        help_text='每行输入一个敏感词'
    )

    def clean_words(self):
        words_text = self.cleaned_data['words']
        words = [word.strip() for word in words_text.split('\n') if word.strip()]
        
        if not words:
            raise forms.ValidationError('请至少输入一个敏感词')
        
        # 检查重复
        existing_words = set(SensitiveWord.objects.values_list('word', flat=True))
        new_words = []
        duplicates = []
        
        for word in words:
            if len(word) < 2:
                continue
            if word in existing_words:
                duplicates.append(word)
            else:
                new_words.append(word)
                existing_words.add(word)  # 避免批量添加中的重复
        
        if duplicates:
            raise forms.ValidationError(f'以下敏感词已存在：{", ".join(duplicates)}')
        
        return new_words

class BlackLinkForm(forms.ModelForm):
    class Meta:
        model = BlackLink
        fields = ['url', 'description', 'risk_level']
        widgets = {
            'url': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '请输入黑链地址（域名或完整URL）'
            }),
            'description': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '请输入描述（可选）'
            }),
            'risk_level': forms.Select(attrs={
                'class': 'form-select'
            }),
        }
        labels = {
            'url': '黑链地址',
            'description': '描述',
            'risk_level': '风险等级',
        }

    def clean_url(self):
        url = self.cleaned_data['url'].strip()
        if len(url) < 3:
            raise forms.ValidationError('黑链地址长度不能少于3个字符')
        
        # 支持域名和完整URL格式
        # 基本格式验证：包含点号或是完整URL
        if not ('.' in url or url.startswith(('http://', 'https://'))):
            raise forms.ValidationError('请输入有效的域名或URL地址')
        
        # 检查是否已存在（编辑时排除自己）
        existing_query = BlackLink.objects.filter(url=url)
        if self.instance.pk:
            existing_query = existing_query.exclude(pk=self.instance.pk)
        
        if existing_query.exists():
            raise forms.ValidationError('该黑链地址已存在')
        
        return url

class BatchBlackLinkForm(forms.Form):
    urls = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 10,
            'placeholder': '请输入黑链地址，每行一个\n支持域名格式：example.com\n或完整URL：https://example.com'
        }),
        label='批量添加黑链',
        help_text='每行输入一个黑链地址，支持域名或完整URL格式'
    )
    
    risk_level = forms.ChoiceField(
        choices=BlackLink.RISK_LEVEL_CHOICES,
        initial='medium',
        widget=forms.Select(attrs={
            'class': 'form-select'
        }),
        label='批量设置风险等级'
    )

    def clean_urls(self):
        urls_text = self.cleaned_data['urls']
        urls = [url.strip() for url in urls_text.split('\n') if url.strip()]
        
        if not urls:
            raise forms.ValidationError('请至少输入一个黑链地址')
        
        # 检查重复
        existing_urls = set(BlackLink.objects.values_list('url', flat=True))
        new_urls = []
        duplicates = []
        invalid_urls = []
        
        for url in urls:
            # 验证长度和基本格式
            if len(url) < 3:
                invalid_urls.append(url)
                continue
            
            # 支持域名和完整URL格式
            if not ('.' in url or url.startswith(('http://', 'https://'))):
                invalid_urls.append(url)
                continue
                
            if url in existing_urls:
                duplicates.append(url)
            else:
                new_urls.append(url)
                existing_urls.add(url)  # 避免批量添加中的重复
        
        error_messages = []
        if duplicates:
            error_messages.append(f'以下黑链已存在：{", ".join(duplicates[:5])}')
        if invalid_urls:
            error_messages.append(f'以下黑链格式不正确：{", ".join(invalid_urls[:5])}')
        
        if error_messages:
            raise forms.ValidationError('; '.join(error_messages))
        
        return new_urls