locals {
  common_tags = merge(
    {
      project = var.project
      env     = var.environment
      service = var.service
    },
    var.owner != "" ? { owner = var.owner } : {},
    var.cost_center != "" ? { "cost-center" = var.cost_center } : {},
  )
}

# Resources are intentionally absent in this skeleton. They will be extracted
# from the legacy monorepo configuration and provisioned greenfield only after
# backend, cost, region, project and approval checkpoints are complete.
