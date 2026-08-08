import json
import os
import boto3


def load_secrets(secret_name: str = "bestnotes/api-keys", region: str = "us-east-2") -> None:
    client = boto3.client("secretsmanager", region_name=region)
    response = client.get_secret_value(SecretId=secret_name)
    secrets = json.loads(response["SecretString"])
    for key, value in secrets.items():
        os.environ.setdefault(key, value)
