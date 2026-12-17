from google.auth import aws


def workload_credentials(audience):
    """Exchange Lambda's temporary AWS environment credentials with Google."""
    return aws.Credentials(
        audience=audience,
        subject_token_type="urn:ietf:params:aws:token-type:aws4_request",
        token_url="https://sts.googleapis.com/v1/token",
        credential_source={
            "environment_id": "aws1",
            "regional_cred_verification_url": "https://sts.{region}.amazonaws.com?Action=GetCallerIdentity&Version=2011-06-15",
        },
        scopes=["https://www.googleapis.com/auth/cloud-platform"],
    )
