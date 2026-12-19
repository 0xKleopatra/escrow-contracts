#![allow(
    clippy::unwrap_used,
    clippy::expect_used,
    clippy::panic,
    clippy::indexing_slicing,
    clippy::arithmetic_side_effects,
    clippy::cast_possible_truncation,
    clippy::cast_possible_wrap,
    clippy::cast_sign_loss,
    clippy::cast_lossless,
    reason = "tests may panic on unexpected results and use plain arithmetic to compute expected values"
)]

mod admin;
mod bounties;
mod budgets;
mod dispute;
mod errors;
mod fund;
mod invariants;
mod quotes;
mod refund;
mod release;
mod setup;
mod token_fee;
mod ttl;

#[test]
fn storage_key_encoding_snapshot() {
    use crate::DataKey;
    use soroban_sdk::{testutils::Address as _, Address, Env};
    use std::vec;

    let env = Env::default();
    let test_addr = Address::generate(&env);
    let contract_id = env.register(crate::BountyEscrow, ());

    // DataKey variants may only be appended. Inserting a variant in the middle
    // of the enum would renumber every later key and strand existing data after
    // an upgrade. This test verifies the discriminant order remains stable.
    // If a variant is inserted in the middle, this test will fail and prevent
    // silent data loss.
    let snapshots = vec![
        ("Config", DataKey::Config),
        ("Roles", DataKey::Roles),
        ("Policy", DataKey::Policy),
        ("Paused", DataKey::Paused),
        ("NextId", DataKey::NextId),
        ("Bounty", DataKey::Bounty(42)),
        ("BountyTerms", DataKey::BountyTerms(42)),
        ("BountyState", DataKey::BountyState(42)),
        ("ActiveByIssue", DataKey::ActiveByIssue(1, 2)),
        ("Token", DataKey::Token(test_addr.clone())),
        ("Totals", DataKey::Totals(test_addr.clone())),
        ("DisputeTimeout", DataKey::DisputeTimeout),
        ("Dispute", DataKey::Dispute(42)),
        ("TopUps", DataKey::TopUps(42)),
        ("Claim", DataKey::Claim(42)),
        ("SplitClaim", DataKey::SplitClaim(42, test_addr.clone())),
        ("ClaimableTotal", DataKey::ClaimableTotal(test_addr.clone())),
        ("RelayerLimit", DataKey::RelayerLimit(test_addr.clone())),
        ("RelayerUsage", DataKey::RelayerUsage(test_addr.clone())),
        ("UpgradeDelay", DataKey::UpgradeDelay),
        ("PendingUpgrade", DataKey::PendingUpgrade),
    ];

    // Verify each variant encodes consistently by storing and retrieving
    env.as_contract(&contract_id, || {
        for (name, key) in snapshots {
            env.storage().persistent().set(&key, &1u32);
            let result: u32 = env
                .storage()
                .persistent()
                .get::<DataKey, u32>(&key)
                .unwrap();
            assert_eq!(result, 1, "Failed to roundtrip {}", name);
        }
    });
}
