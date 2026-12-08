from aiogram import Router, F
from aiogram.types import Message, MessageOriginChannel
from aiogram.filters import Command
from db import ChannelThreadMappingRepository
from services import PostKeyboardService, AnonCommentService
from config import settings
import logging

logger = logging.getLogger(__name__)
router = Router(name="group")

@router.message(
    F.chat.id == settings.DISCUSSION_GROUP_ID,
    F.is_automatic_forward,  # manual forwards by members must not repoint a post's thread
    F.forward_origin.type == "channel",
    F.forward_origin.chat.id == settings.CHANNEL_ID,
)
async def handleChannelForward(
    message: Message,
    channelThreadRepo: ChannelThreadMappingRepository,
    postKeyboards: PostKeyboardService,
):
    """
    when channel post is auto-forwarded to linked discussion group:
    - persist channel_post -> group thread_id mapping to db (used by /anon)
    - add the 💬 Comments button to the post if it was sent with an alias
    """
    origin: MessageOriginChannel = message.forward_origin
    channelMsgId = origin.message_id
    if not channelMsgId: return

    try:
        await channelThreadRepo.upsert(channelPostId=channelMsgId, groupThreadId=message.message_id)
        logger.info(f"[THREAD] stored mapping: channelPost={channelMsgId} -> groupThread={message.message_id}")
    except Exception as e:
        logger.warning(f"[THREAD] failed to store thread mapping for post {channelMsgId}: {e}")

    await postKeyboards.onThreadCreated(channelMsgId, message.message_id)


@router.message(
    F.chat.id == settings.DISCUSSION_GROUP_ID,
    Command("anon")
)
async def handleAnonInGroup(message: Message, anonCommentService):
    await anonCommentService.handle(message)


@router.message(
    F.chat.id == settings.DISCUSSION_GROUP_ID,
    F.reply_to_message.as_("replyTo")
)
async def handleReplyToComment(message: Message, anonCommentService: AnonCommentService, replyTo: Message):
    replierId = message.from_user.id if message.from_user else 0
    await anonCommentService.notifyCommentAuthor(replyTo.message_id, message.message_id, replierId)
