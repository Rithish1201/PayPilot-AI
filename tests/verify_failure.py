"""Standalone script to verify live payment failure endpoint and audit logging."""

import requests

def verify_live_failure():
    s = requests.Session()
    # 1. Reset
    r = s.post('http://localhost:5000/api/dev/reset')
    print('1. Dev Reset:', r.status_code)

    # 2. Add to cart
    r = s.post('http://localhost:5000/api/cart/add', json={'product_id': 1, 'quantity': 1})
    print('2. Cart Add:', r.status_code)

    # 3. Create checkout order
    r = s.post('http://localhost:5000/api/payment/create-order')
    order_data = r.json()
    internal_id = order_data['internal_order_id']
    rzp_id = order_data.get('razorpay_order_id')
    print(f'3. Order created: {internal_id} | Razorpay ID: {rzp_id}')

    # 4. Simulate payment failure event from frontend
    r = s.post('http://localhost:5000/api/payment/failed', json={
        'internal_order_id': internal_id,
        'razorpay_order_id': rzp_id,
        'error_code': 'BAD_REQUEST_ERROR',
        'error_description': 'Payment could not be completed at demo bank',
        'error_source': 'bank',
        'error_step': 'payment_authorization',
        'error_reason': 'payment_failed',
        'payment_id': 'pay_demo_failed_123'
    })
    print('4. Failure recorded:', r.status_code, r.json())

    # 5. Check order status
    r = s.get(f'http://localhost:5000/api/payment/status/{internal_id}')
    status = r.json()['order']['status']
    print(f'5. Order status in DB: {status}')
    assert status == 'PAYMENT_FAILED'

    # 6. Check audit log
    r = s.get('http://localhost:5000/api/audit?category=payment')
    events = r.json()['events']
    print('\n6. Recent payment audit events:')
    for e in events[:4]:
        print(f"  - [{e['actor']}] {e['action_type']} ({e['status']}): {e['description']}")

    # 7. Check merchant metrics to guarantee revenue is 0
    r = s.get('http://localhost:5000/api/merchant/metrics')
    metrics = r.json()['metrics']
    print(f"\n7. Merchant Metrics: Verified Orders={metrics['verified_test_orders']}, Revenue=INR {metrics['total_test_revenue']}")
    assert metrics['verified_test_orders'] == 0
    assert metrics['total_test_revenue'] == 0.0
    print('\n=== ALL LIVE PAYMENT FAILURE TESTS PASSED ===')

if __name__ == '__main__':
    verify_live_failure()
