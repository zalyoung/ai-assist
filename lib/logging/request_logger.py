from lib.feature_flags import FeatureFlag, is_feature_enabled
from lib.verbose_ai_logs import enabled_instance_verbose_ai_logs

ENABLE_REQUEST_LOGGING = False
CUSTOM_MODELS_ENABLED = False


def can_log_request_data():
    return (
        ENABLE_REQUEST_LOGGING
        or (CUSTOM_MODELS_ENABLED and enabled_instance_verbose_ai_logs())
        or (
            not CUSTOM_MODELS_ENABLED
            and is_feature_enabled(FeatureFlag.EXPANDED_AI_LOGGING)
        )
    )
