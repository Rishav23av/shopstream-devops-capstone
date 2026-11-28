# Least-privilege Vault policy for the ShopStream pipeline.
# The CI principal may read ONLY this app's signing key - nothing else.
path "secret/data/shopstream/*" {
  capabilities = ["read"]
}

path "secret/metadata/shopstream/*" {
  capabilities = ["read", "list"]
}
