from pydantic import SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: SecretStr
    rabbitmq_host: str
    rabbitmq_port: int = 5672
    rabbitmq_username: str
    rabbitmq_password: SecretStr
    queue_name: str = "orders"
    db_pool_min_size: int = 1
    db_pool_max_size: int = 10
    startup_timeout_seconds: float = 120
