import os

os.environ.setdefault("RABBIT_EXCHANGE", "dios.events")
os.environ.setdefault("RABBIT_PRODUCER", "dios.media-intelligence")
os.environ.setdefault("SRV_IAM_BASE_URL", "http://localhost:8080")
os.environ.setdefault("SRV_MEDIA_BASE_URL", "http://localhost:8000")
os.environ.setdefault("SRV_MEDIA_NAMESPACE", "media-intelligence")
os.environ.setdefault("SRV_MEDIA_CLIENT_ID", "test-client")
os.environ.setdefault("SRV_MEDIA_CLIENT_SECRET", "test-secret")
