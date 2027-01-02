'use client';

import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { CreditCard, Loader2 } from 'lucide-react';
import { apiClient } from '@/lib/api';

declare global {
  interface Window {
    Razorpay: any;
  }
}

interface PaymentButtonProps {
  serviceRequestId: number;
  amount: number;
  onSuccess?: () => void;
  onError?: (error: string) => void;
}

export default function PaymentButton({ 
  serviceRequestId, 
  amount, 
  onSuccess, 
  onError 
}: PaymentButtonProps) {
  const [loading, setLoading] = useState(false);

  const loadRazorpayScript = () => {
    return new Promise((resolve) => {
      const script = document.createElement('script');
      script.src = 'https://checkout.razorpay.com/v1/checkout.js';
      script.onload = () => resolve(true);
      script.onerror = () => resolve(false);
      document.body.appendChild(script);
    });
  };

  const handlePayment = async () => {
    setLoading(true);

    try {
      // Load Razorpay script
      const scriptLoaded = await loadRazorpayScript();
      if (!scriptLoaded) {
        throw new Error('Failed to load Razorpay SDK');
      }

      // Create order. The server prices it from the accepted quote; no amount is sent.
      const { data: orderData } = await apiClient.post('/payments/create-order/', {
        service_request_id: serviceRequestId,
      });

      // Razorpay options
      const options = {
        key: orderData.key_id,
        amount: orderData.amount_paise,
        currency: 'INR',
        name: 'VehicAid',
        description: `Payment for Service Request #${serviceRequestId}`,
        order_id: orderData.order_id,
        handler: async function (response: any) {
          try {
            // Verify payment
            const { data: verifyData } = await apiClient.post('/payments/verify/', {
              payment_id: orderData.payment_id,
              razorpay_order_id: response.razorpay_order_id,
              razorpay_payment_id: response.razorpay_payment_id,
              razorpay_signature: response.razorpay_signature,
            });

            if (verifyData.success) {
              onSuccess?.();
            } else {
              throw new Error('Payment verification failed');
            }
          } catch (error: any) {
            onError?.(error?.response?.data?.error || (error instanceof Error ? error.message : 'Payment verification failed'));
          } finally {
            setLoading(false);
          }
        },
        prefill: {
          name: '',
          email: '',
          contact: ''
        },
        theme: {
          color: '#2563eb'
        },
        modal: {
          ondismiss: function() {
            setLoading(false);
          }
        }
      };

      const razorpay = new window.Razorpay(options);
      razorpay.open();

    } catch (error: any) {
      setLoading(false);
      onError?.(error?.response?.data?.error || (error instanceof Error ? error.message : 'Payment failed'));
    }
  };

  return (
    <Button
      onClick={handlePayment}
      disabled={loading}
      className="w-full h-auto bg-blue-600 hover:bg-blue-700 text-white font-black py-4 rounded-xl shadow-lg shadow-blue-500/20 active:scale-95 transition-transform"
    >
      {loading ? (
        <>
          <Loader2 className="w-4 h-4 mr-2 animate-spin" />
          Processing...
        </>
      ) : (
        <>
          <CreditCard className="w-4 h-4 mr-2" />
          Pay ₹{amount}
        </>
      )}
    </Button>
  );
}
