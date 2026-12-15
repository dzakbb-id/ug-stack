"""Community & Customer Service chat + AI Assistant Bot routes."""
from fastapi import APIRouter, Form, Request

from routes.deps import current_user, redirect_with_flash, render
from services import chat as chat_service, roles

router = APIRouter()

QUICK_PROMPTS = [
    "Cara login / sinkron NPM?",
    "Bagaimana cara upload foto profil?",
    "Syarat lulus Quiz & Sertifikat?",
    "Bagaimana Binary Search bekerja?",
    "Cara reset lupa password?",
]


@router.get("/chat")
async def chat_page(request: Request, channel: str = "umum"):
    ch = channel if channel in chat_service.CHANNELS else "umum"
    user = current_user(request)
    return render(
        request,
        "chat.html",
        {
            "title": "Diskusi & Layanan CS",
            "active_nav": "chat",
            "channels": chat_service.CHANNELS,
            "channel": ch,
            "messages": chat_service.list_messages(ch),
            "quick_prompts": QUICK_PROMPTS,
            "can_moderate": roles.can_manage_content(user),
        },
    )


@router.get("/chat/messages")
async def chat_messages_partial(request: Request, channel: str = "umum"):
    ch = channel if channel in chat_service.CHANNELS else "umum"
    user = current_user(request)
    return render(
        request,
        "partials/chat_messages.html",
        {
            "channel": ch,
            "messages": chat_service.list_messages(ch),
            "can_moderate": roles.can_manage_content(user),
        },
    )


@router.post("/chat/send")
async def chat_send(request: Request, channel: str = Form("umum"), text: str = Form("")):
    ch = channel if channel in chat_service.CHANNELS else "umum"
    user = current_user(request)
    if not user:
        if request.headers.get("HX-Request") == "true":
            return render(
                request,
                "partials/chat_messages.html",
                {
                    "channel": ch,
                    "messages": chat_service.list_messages(ch),
                    "can_moderate": False,
                },
                toast="Silakan login terlebih dahulu.",
                toast_kind="err",
            )
        return redirect_with_flash("/login", "Silakan login terlebih dahulu.", "warn")

    ok, msg = chat_service.send_message(user, ch, text)
    if request.headers.get("HX-Request") == "true":
        return render(
            request,
            "partials/chat_messages.html",
            {
                "channel": ch,
                "messages": chat_service.list_messages(ch),
                "can_moderate": roles.can_manage_content(user),
            },
            toast=msg if not ok else None,
            toast_kind="err" if not ok else "ok",
        )
    return redirect_with_flash(f"/chat?channel={ch}", msg, kind="ok" if ok else "err")


@router.post("/chat/delete/{msg_id}")
async def chat_delete(request: Request, msg_id: int, channel: str = Form("umum")):
    ch = channel if channel in chat_service.CHANNELS else "umum"
    user = current_user(request)
    ok, msg = chat_service.delete_message(user, msg_id)
    if request.headers.get("HX-Request") == "true":
        return render(
            request,
            "partials/chat_messages.html",
            {
                "channel": ch,
                "messages": chat_service.list_messages(ch),
                "can_moderate": roles.can_manage_content(user),
            },
            toast=msg,
            toast_kind="ok" if ok else "err",
        )
    return redirect_with_flash(f"/chat?channel={ch}", msg, kind="ok" if ok else "err")
