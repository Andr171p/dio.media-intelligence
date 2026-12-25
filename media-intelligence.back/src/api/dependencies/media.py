from src.infra.services.media import SrvMediaClient, SrvMediaConfig

media_config = SrvMediaConfig()
media_client = SrvMediaClient(media_config)

__all__ = ["media_client", "media_config"]
