from django.core.management.base import BaseCommand
from monitor.models import SensitiveWord

class Command(BaseCommand):
    help = '初始化默认敏感词数据'

    def handle(self, *args, **options):
        # 默认敏感词列表
        default_words = [
            # 政治敏感词
            '分裂', '反动', '颠覆', '极端主义', '恐怖主义',
            
            # 赌博相关
            '赌博', '赌场', '博彩', '赌钱', '赌球', '赌马', '彩票代理',
            '百家乐', '德州扑克', '老虎机', '轮盘赌',
            
            # 暴力相关
            '暴力', '血腥', '杀害', '谋杀', '爆炸', '枪支',
            
            # 毒品相关
            '毒品', '大麻', '海洛因', '冰毒', '摇头丸', '吸毒', '贩毒',
            
            # 色情相关
            '色情', '黄色网站', '成人内容', '情色',
            
            # 欺诈相关
            '诈骗', '传销', '庞氏骗局', '非法集资', '高利贷',
            
            # 黑客相关
            '黑客', '破解', '木马', '病毒', '恶意软件',
            
            # 其他违法内容
            '假证件', '假币', '洗钱', '逃税',
        ]
        
        created_count = 0
        existing_count = 0
        
        for word in default_words:
            word_obj, created = SensitiveWord.objects.get_or_create(word=word)
            if created:
                created_count += 1
                self.stdout.write(f'添加敏感词: {word}')
            else:
                existing_count += 1
        
        self.stdout.write(
            self.style.SUCCESS(
                f'初始化完成！新增 {created_count} 个敏感词，跳过 {existing_count} 个已存在的敏感词。'
            )
        )