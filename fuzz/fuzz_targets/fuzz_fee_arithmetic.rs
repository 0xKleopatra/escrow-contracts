#![no_main]
use libfuzzer_sys::fuzz_target;
use bounty_escrow::fees::{fee, net, portion, share, BPS_DENOMINATOR, MAX_FEE_BPS};

fuzz_target!(|data: &[u8]| {
    if data.len() < 20 {
        return;
    }

    let amount = i128::from_le_bytes([
        data[0], data[1], data[2], data[3], data[4], data[5], data[6], data[7],
        data[8], data[9], data[10], data[11], data[12], data[13], data[14], data[15],
    ]);
    let bps = u32::from_le_bytes([data[16], data[17], data[18], data[19]]);

    // Skip negative amounts and amounts that would overflow
    if amount < 0 || amount > i128::MAX / BPS_DENOMINATOR {
        return;
    }

    // Clamp bps to valid range to avoid InvalidFee errors
    let clamped_bps = std::cmp::min(bps, MAX_FEE_BPS);
    let portion_bps = std::cmp::min(bps, 10_000);

    if let (Ok(f), Ok(n)) = (fee(amount, clamped_bps), net(amount, clamped_bps)) {
        // fee + net = amount (conservation: no phantom amounts created or destroyed)
        assert_eq!(
            f + n, amount,
            "fee + net should equal amount: {} + {} != {}",
            f, n, amount
        );
        assert!(f >= 0, "fee should never be negative");
        assert!(n >= 0, "net should never be negative");
    }

    if let (Ok(p), Ok(_f)) = (portion(amount, portion_bps), fee(amount, clamped_bps)) {
        // portion is non-negative
        assert!(p >= 0, "portion should never be negative");
        // portion is monotonic: higher bps = higher portion
        if let Ok(p2) = portion(amount, portion_bps.saturating_add(1)) {
            assert!(p <= p2, "portion should be monotonic in bps");
        }
    }

    if let Ok(net_amount) = net(amount, clamped_bps) {
        if let Ok(s) = share(net_amount, portion_bps) {
            // share result should be <= net amount
            assert!(s <= net_amount, "share should not exceed net amount");
            assert!(s >= 0, "share should never be negative");
        }
    }
});
