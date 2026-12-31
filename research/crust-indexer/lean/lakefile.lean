import Lake
open Lake DSL

package «crust_indexer» where
  leanOptions := #[]

@[default_target]
lean_lib «CrustIndexer» where
  roots := #[`CrustIndexer]
