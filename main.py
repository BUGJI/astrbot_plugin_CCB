from astrbot.api.event import filter, AstrMessageEvent, MessageEventResult
import astrbot.api.message_components as Comp
from astrbot.api.star import Context, Star, register
from astrbot.api import logger # 使用 astrbot 提供的 logger 接口
from astrbot.api import AstrBotConfig
import random, re
import asyncio
from datetime import datetime
from typing import Optional

class CCB(Star):
    
    QQ_PATTERN = re.compile(r'^\d{5,12}$')
    
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config
        self.bot_qq = str(config.get("bot_qq", ""))
    
    async def _check_and_reset_if_needed(self, target_qq: str) -> bool:
        """检查用户是否需要重置（跨天），返回是否进行了重置"""
        today = datetime.now().strftime("%Y-%m-%d")
        last_date_key = f"{target_qq}_last_date"
        last_date = await self.get_kv_data(last_date_key, "")
        
        if last_date != today:
            # 新的一天，重置该用户的注入量
            await self.put_kv_data(target_qq, 0)
            await self.put_kv_data(last_date_key, today)
            logger.info(f"[CCB插件] 用户 {target_qq} 在新的一天重置了注入量")
            return True
        return False
        
    @filter.command("草")
    async def inject(self, event: AstrMessageEvent, qq: str = None):
        '''草群友，可以为他注入随机ml''' 
        if qq is None:
            yield event.plain_result(f"请艾特注入对象")
        # 1. 转换成合法类型
        if qq is not None:
            qq = str(qq)
        
        # 2. 获取待估价的QQ号
        target_qq = await self._extract_target_qq(event, qq)
        if not target_qq:
            yield event.plain_result(" 无法获取有效的QQ号，请通过@、直接输入或回复消息指定QQ号")
            return
        
        # 3. 验证QQ号格式
        if not self._is_valid_qq(target_qq):
            yield event.plain_result(f" '{target_qq}' 不是有效的QQ号（应为5-12位数字）")
            return
        
        last_value = await self.get_kv_data(target_qq, 0)
        # 检查并重置（如果到了新的一天），重置后重新获取
        if await self._check_and_reset_if_needed(target_qq):
            last_value = 0  # 已经重置过了
            logger.info(f"[CCB插件] 用户 {target_qq} 注入量已在新的一天重置")
        
        if last_value>=1000:
            yield event.plain_result(f"{target_qq} 以{last_value}ml的注入量被草晕，不要再草了")
            # return
        
        value = random.randint(30,100)
        await self.put_kv_data(target_qq, last_value + value)
        yield event.plain_result(f"已为他注入 {value}ml")

    @filter.command("注入查询")
    async def lookup(self, event: AstrMessageEvent, qq: str = None):
        '''查询群友被注入的量'''
        
        if qq is not None:
            qq = str(qq)
        
        # 2. 获取待估价的QQ号
        target_qq = await self._extract_target_qq(event, qq)
        if not target_qq:
            yield event.plain_result(" 无法获取有效的QQ号，请通过@、直接输入或回复消息指定QQ号")
            return
        
        # 3. 验证QQ号格式
        if not self._is_valid_qq(target_qq):
            yield event.plain_result(f" '{target_qq}' 不是有效的QQ号（应为5-12位数字）")
            return
        
        last_value = await self.get_kv_data(target_qq, 0)
        # 检查并重置（如果到了新的一天），重置后重新获取
        if await self._check_and_reset_if_needed(target_qq):
            last_value = 0
            yield event.plain_result(f"新的一天到了！{target_qq} 注入量已重置，当前 0ml")
            return
        
        yield event.plain_result(f"{target_qq} 累计被注入 {last_value}ml")

    async def terminate(self):
        '''可选择实现 terminate 函数，当插件被卸载/停用时会调用。'''        
    
    def _extract_at_qq(self, event: AstrMessageEvent) -> Optional[str]:
        """
        从消息中提取被@的QQ号（排除作为命令前缀的机器人自己）
        
        处理逻辑：
        1. 如果消息第一项是@机器人，则将其视为命令前缀并跳过
        2. 返回后续第一个非机器人@的QQ号
        
        Args:
            event: 消息事件对象
            
        Returns:
            Optional[str]: 被@的其他QQ号，没有则返回None
        """
        message_chain = event.message_obj.message
        if not isinstance(message_chain, list) or len(message_chain) == 0:
            return None
        
        start_index = 0
        
        # 检查第一项是否为@机器人（命令前缀）
        first_comp = message_chain[0]
        if isinstance(first_comp, Comp.At):
            if not self.bot_qq or str(first_comp.qq) == self.bot_qq:
                start_index = 1
        
        # 从剩余消息中查找第一个@
        for component in message_chain[start_index:]:
            if isinstance(component, Comp.At) and str(component.qq):
                return str(component.qq)
        
        return None
    
    async def _extract_target_qq(self, event: AstrMessageEvent, input_qq: Optional[str]) -> Optional[str]:
        """从多种来源提取目标QQ号"""
        # 1. 从@提及中提取（已处理命令前缀情况）
        at_qq = self._extract_at_qq(event)
        if at_qq:
            return at_qq
        
        # 2. 从命令参数中提取
        if input_qq and input_qq.strip():
            return input_qq.strip()
        
        # 3. 从发送者ID提取
        return event.get_sender_id()
    
    def _is_valid_qq(self, qq: str) -> bool:
        """
        验证QQ号是否有效
        
        Args:
            qq: 待验证的QQ号
            
        Returns:
            bool: 是否为有效QQ号
        """
        if not qq or not isinstance(qq, str):
            return False
        
        qq = qq.strip()
        return bool(self.QQ_PATTERN.match(qq))
    
