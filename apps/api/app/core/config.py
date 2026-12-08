"""Uygulama yapılandırması.

Tüm ayarlar ortam değişkenlerinden okunur (.env). API anahtarları kaynak
kodda tutulmaz; prensip gereği yalnızca ortamdan gelir.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Genel ---
    app_env: str = "development"
    app_name: str = "AI Creative Studio"
    app_base_url: str = "http://localhost:3000"
    auth_enabled: bool = False

    # --- Veritabanı ---
    database_url: str = (
        "postgresql+psycopg://acs:acs_dev_password@postgres:5432/ai_creative_studio"
    )

    # --- Redis / Celery ---
    redis_url: str = "redis://redis:6379/0"
    celery_broker_url: str = "redis://redis:6379/0"
    celery_result_backend: str = "redis://redis:6379/1"

    # --- Depolama ---
    storage_backend: str = "local"
    storage_root: str = "/app/data"

    # --- Yükleme limitleri ---
    max_upload_mb: int = 50

    # --- AI sağlayıcıları ---
    # Metin sağlayıcısı: yerel Ollama (varsayılan). Model ayarlanmazsa veya
    # servis erişilemezse üretim DEVRE DIŞI kalır; sistem sahte çıktı üretmez.
    text_provider: str = "ollama"
    text_provider_api_key: str = ""
    text_provider_model: str = ""
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen3:30b"
    ollama_timeout_seconds: int = 300
    ollama_num_ctx: int = 8192
    ollama_top_p: float = 0.9
    ollama_top_k: int = 40
    ollama_vision_model: str = "qwen2.5vl:7b"  # marka referans görselleri için görü modeli (boş = kapalı)

    # Yerel ComfyUI (görsel üretimi)
    comfyui_enabled: bool = True
    comfyui_base_url: str = "http://host.docker.internal:8188"
    comfyui_default_workflow: str = "realvis_xl_txt2img"

    # Video sağlayıcısı (bulut; varsayılan KAPALI — Veo süre uyumu doğrulanana kadar).
    video_enabled: bool = False
    video_provider: str = "openrouter"
    video_provider_api_key: str = ""

    # OpenRouter (bulut) — video üretimi
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_video_model: str = "google/veo-3.1"
    openrouter_text_model: str = "qwen/qwen3-30b-a3b"

    # --- Yönetici AI (chatbot/orkestratör) modeli ---
    # Sohbet + araç seçimi bu sağlayıcıdan gelir. Üretim (plan/görsel/video) yerelde kalır.
    # "ollama" (yerel) veya "openrouter" (bulut, güçlü function-calling).
    chat_provider: str = "ollama"
    chat_model: str = "openai/gpt-4o-mini"   # chat_provider=openrouter iken kullanılır

    # --- Medya işleme ---
    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"

    # --- Maliyet takibi ---
    cost_tracking_enabled: bool = True

    # --- Agent (orkestratör) ---
    agent_max_items: int = 6          # plan başına en fazla görev
    agent_horizon_days: int = 7       # planlama ufku
    agent_weekly_enabled: bool = False  # haftalık otomatik dry-run planlama
    agent_director_enabled: bool = False  # günlük İçerik Direktörü döngüsü (otonomiye göre)
    agent_reflection_enabled: bool = True  # plan sonrası 1 tur öz-değerlendirme (denetim)
    agent_reel_generate_scenes: bool = True  # reel videosu: her sahne ayrı AI görsel (zengin, yavaş)

    # --- İçerik/marka varsayılanları (Track 0 kararları) ---
    default_phone: str = "0850 303 01 60"
    default_departure_cities: str = "Taşova, Erbaa, Niksar, Tokat"
    brief_think: bool = True          # brief üretiminde düşünme modu

    # --- Meta (Instagram) yayın — Facebook Login (Page'li) ---
    meta_enabled: bool = False
    meta_access_token: str = ""       # Page access token
    meta_ig_user_id: str = ""         # Instagram Business Account ID
    meta_page_id: str = ""
    meta_graph_host: str = "graph.facebook.com"
    meta_api_version: str = "v23.0"
    public_media_base_url: str = ""   # medyanın herkese açık taban adresi (tünel/sunucu)

    # --- Upload-Post (yönetilen yayın; Meta uygulaması gerekmez) ---
    upload_post_api_key: str = ""
    upload_post_user: str = ""        # panelde belirlediğin profil adı
    upload_post_base_url: str = "https://api.upload-post.com"

    # --- Yayın ANA ANAHTARI (varsayılan KAPALI) ---
    # Erova IG hesabı canlı kullanımda: hiçbir paylaşım/taslak yapılmaz.
    # Bu bayrak açıkça açılmadıkça yayın servisi hata verir.
    publishing_enabled: bool = False
    # Yalnızca bu Upload-Post profiline izin ver (ör. "test_prof").
    # Doluyken başka profil (canlı "erova") yayına kapatılır.
    publishing_test_user: str = ""

    # --- Topluluk (yorum/DM) ---
    # Okuma + taslak serbest; GÖNDERME varsayılan KAPALI (insan onayı + bayrak).
    community_send_enabled: bool = False
    # Otomatik cevap: yeni yorum/DM gelince asistan yazıp OTOMATİK gönderir.
    community_auto_reply_enabled: bool = False

    # --- Faz 2: İstatistik (SALT-OKUMA) ---
    # Yayınlanan içeriğin platform metriklerini periyodik topla. Hiçbir yazma
    # çağrısı yapmaz; yayın durumundan bağımsızdır.
    analytics_enabled: bool = True

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
