# Example only. Do not use before the backend/bootstrap checkpoint.
# Final key topology must reflect the single-owner rule for shared resources.
bucket         = "CHANGE_ME_TFSTATE_BUCKET"
key            = "garage-flow-auth-lambda/homologacao/terraform.tfstate"
region         = "CHANGE_ME_SELECTED_REGION"
use_lockfile   = true
encrypt        = true
