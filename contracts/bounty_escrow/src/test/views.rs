use soroban_sdk::{
    testutils::{Address as _, Events as _},
    token::StellarAssetClient,
    Address, Event as _,
};

use super::setup::*;
use crate::events;

#[test]
fn get_claim_is_none_then_pending_then_claimed() {
    let c = Ctx::new();
    let id = c.fund(1);
    assert!(c.client.get_claim(&id).is_none());

    StellarAssetClient::new(&c.env, &c.token).set_authorized(&c.winner, &false);
    let settlement = c.client.release(&c.maintainer, &id, &c.winner);
    assert!(settlement.deferred);
    let pending = c.client.get_claim(&id).unwrap();
    assert_eq!(pending.winner, c.winner);
    assert_eq!(pending.net, 97 * UNIT);
    assert!(!pending.claimed);

    StellarAssetClient::new(&c.env, &c.token).set_authorized(&c.winner, &true);
    c.client.claim(&c.winner, &id);
    let collected = c.client.get_claim(&id).unwrap();
    assert_eq!(collected.winner, c.winner);
    assert_eq!(collected.net, 97 * UNIT);
    assert!(collected.claimed);
}

#[test]
fn claimable_total_is_zero_for_unseen_tokens_and_clears_on_claim() {
    let c = Ctx::new();
    let unseen = Address::generate(&c.env);
    assert_eq!(c.client.claimable_total(&unseen), 0);
    assert_eq!(c.client.claimable_total(&c.token), 0);

    let id = c.fund(1);
    StellarAssetClient::new(&c.env, &c.token).set_authorized(&c.winner, &false);
    let settlement = c.client.release(&c.maintainer, &id, &c.winner);
    assert!(settlement.deferred);
    assert_eq!(c.client.claimable_total(&c.token), 97 * UNIT);
    assert_eq!(c.client.claimable_total(&c.token2), 0);

    StellarAssetClient::new(&c.env, &c.token).set_authorized(&c.winner, &true);
    c.client.claim(&c.winner, &id);
    assert_eq!(c.client.claimable_total(&c.token), 0);
}

#[test]
fn funded_event_payload_carries_grace_secs() {
    let c = Ctx::new();
    let deadline = c.now() + 7 * DAY;
    let id = c.fund(1);
    assert_eq!(c.client.get_bounty(&id).grace_secs, GRACE);

    let expected = events::Funded {
        id,
        maintainer: c.maintainer.clone(),
        repo_id: REPO,
        issue: 1,
        token: c.token.clone(),
        amount: 100 * UNIT,
        fee_bps: FEE_BPS,
        grace_secs: GRACE,
        deadline,
        relayer_allowed: true,
    };
    let all = c.env.events().all();
    assert!(all
        .events()
        .contains(&expected.to_xdr(&c.env, &c.client.address)));
}
