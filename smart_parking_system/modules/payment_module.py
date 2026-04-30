"""
Payment Module for Smart Parking System.
Handles automatic payment calculation and processing.
"""

from typing import Dict, Optional, Any
from datetime import datetime, timedelta
from loguru import logger

from config import settings
from modules.database_module import (
    DatabaseManager, get_db_manager, ParkingEntry, Payment,
    PaymentStatus, EntryStatus, Vehicle
)


class PaymentModule:
    """
    Payment module for calculating and processing parking fees.
    """
    
    def __init__(self, db_manager: DatabaseManager = None):
        """
        Initialize payment module.
        
        Args:
            db_manager: Database manager instance
        """
        self.db_manager = db_manager or get_db_manager()
        self.hourly_rate = settings.HOURLY_RATE
        self.minimum_fee = settings.MINIMUM_FEE
        self.max_daily_fee = settings.MAX_DAILY_FEE
        self.currency = settings.CURRENCY
        
        logger.info("Payment Module initialized")
    
    def calculate_parking_fee(
        self,
        entry_time: datetime,
        exit_time: datetime = None,
        vehicle_type: str = None
    ) -> Dict[str, Any]:
        """
        Calculate parking fee based on duration.
        
        Args:
            entry_time: Vehicle entry time
            exit_time: Vehicle exit time (default: now)
            vehicle_type: Type of vehicle (for potential discounts)
            
        Returns:
            Dictionary with fee breakdown
        """
        if exit_time is None:
            exit_time = datetime.utcnow()
        
        # Calculate duration
        duration = exit_time - entry_time
        duration_seconds = duration.total_seconds()
        duration_hours = duration_seconds / 3600
        
        # Calculate base fee
        base_fee = duration_hours * self.hourly_rate
        
        # Apply minimum fee
        fee = max(base_fee, self.minimum_fee)
        
        # Cap at daily maximum
        days = duration.days + (duration_seconds % 86400) / 86400
        max_fee = days * self.max_daily_fee
        fee = min(fee, max_fee)
        
        # Apply vehicle type discounts (optional)
        discount = 0.0
        discount_reason = None
        
        if vehicle_type:
            # Example discounts - can be customized
            if vehicle_type.lower() in ['electric', 'hybrid']:
                discount = 0.1  # 10% discount for eco-friendly vehicles
                discount_reason = "Eco-friendly vehicle discount"
            elif vehicle_type.lower() in ['motorcycle']:
                discount = 0.5  # 50% discount for motorcycles
                discount_reason = "Motorcycle discount"
        
        if discount > 0:
            fee = fee * (1 - discount)
        
        # Round to 2 decimal places
        fee = round(fee, 2)
        
        return {
            'entry_time': entry_time.isoformat(),
            'exit_time': exit_time.isoformat(),
            'duration_seconds': int(duration_seconds),
            'duration_hours': round(duration_hours, 2),
            'hourly_rate': self.hourly_rate,
            'base_fee': round(base_fee, 2),
            'discount_percent': discount * 100,
            'discount_reason': discount_reason,
            'final_fee': fee,
            'currency': self.currency,
            'calculated_at': datetime.utcnow().isoformat()
        }
    
    def process_exit_payment(
        self,
        entry_id: int,
        payment_method: str = 'cash',
        transaction_id: str = None
    ) -> Dict[str, Any]:
        """
        Process payment when vehicle exits.
        
        Args:
            entry_id: Parking entry ID
            payment_method: Payment method (cash, card, app, etc.)
            transaction_id: External transaction ID
            
        Returns:
            Dictionary with payment result
        """
        session = self.db_manager.get_session()
        try:
            # Get parking entry
            entry = session.query(ParkingEntry).get(entry_id)
            
            if not entry:
                return {'success': False, 'error': 'Entry not found'}
            
            if entry.status != EntryStatus.ACTIVE:
                return {'success': False, 'error': 'Entry already processed'}
            
            # Get vehicle info
            vehicle = session.query(Vehicle).get(entry.vehicle_id)
            vehicle_type = vehicle.vehicle_type if vehicle else None
            
            # Calculate fee
            fee_info = self.calculate_parking_fee(
                entry_time=entry.entry_time,
                vehicle_type=vehicle_type
            )
            
            # Create payment record
            payment = Payment(
                parking_entry_id=entry_id,
                amount=fee_info['final_fee'],
                currency=self.currency,
                payment_method=payment_method,
                status=PaymentStatus.PENDING,
                transaction_id=transaction_id
            )
            
            session.add(payment)
            
            # Update entry
            entry.exit_time = datetime.utcnow()
            entry.status = EntryStatus.EXITED
            
            # Mark payment as paid (assuming immediate payment)
            payment.status = PaymentStatus.PAID
            payment.paid_at = datetime.utcnow()
            
            session.commit()
            
            logger.info(f"Payment processed for entry {entry_id}: {fee_info['final_fee']} {self.currency}")
            
            return {
                'success': True,
                'payment_id': payment.id,
                'amount': fee_info['final_fee'],
                'currency': self.currency,
                'fee_breakdown': fee_info,
                'payment_method': payment_method
            }
            
        except Exception as e:
            session.rollback()
            logger.error(f"Payment processing error: {e}")
            return {'success': False, 'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def get_pending_payments(self) -> list:
        """
        Get all pending payments.
        
        Returns:
            List of pending payment records
        """
        session = self.db_manager.get_session()
        try:
            payments = session.query(Payment).filter(
                Payment.status == PaymentStatus.PENDING
            ).all()
            
            return [p.to_dict() for p in payments]
        except Exception as e:
            logger.error(f"Error getting pending payments: {e}")
            return []
        finally:
            self.db_manager.close_session(session)
    
    def mark_payment_paid(
        self,
        payment_id: int,
        transaction_id: str = None
    ) -> bool:
        """
        Mark a payment as paid.
        
        Args:
            payment_id: Payment ID
            transaction_id: Transaction ID
            
        Returns:
            True if successful
        """
        session = self.db_manager.get_session()
        try:
            payment = session.query(Payment).get(payment_id)
            
            if not payment:
                logger.error(f"Payment {payment_id} not found")
                return False
            
            payment.status = PaymentStatus.PAID
            payment.paid_at = datetime.utcnow()
            
            if transaction_id:
                payment.transaction_id = transaction_id
            
            session.commit()
            logger.info(f"Payment {payment_id} marked as paid")
            return True
        except Exception as e:
            session.rollback()
            logger.error(f"Error marking payment paid: {e}")
            return False
        finally:
            self.db_manager.close_session(session)
    
    def generate_invoice(
        self,
        entry_id: int,
        include_qr_code: bool = False
    ) -> Dict[str, Any]:
        """
        Generate invoice for a parking session.
        
        Args:
            entry_id: Parking entry ID
            include_qr_code: Include QR code for payment
            
        Returns:
            Dictionary with invoice data
        """
        session = self.db_manager.get_session()
        try:
            # Get entry and payment
            entry = session.query(ParkingEntry).get(entry_id)
            payment = session.query(Payment).filter(
                Payment.parking_entry_id == entry_id
            ).first()
            
            if not entry or not payment:
                return {'error': 'Entry or payment not found'}
            
            # Get vehicle info
            vehicle = session.query(Vehicle).get(entry.vehicle_id)
            
            invoice = {
                'invoice_id': f"INV-{entry_id}-{payment.id}",
                'generated_at': datetime.utcnow().isoformat(),
                'vehicle': {
                    'license_plate': entry.license_plate,
                    'type': vehicle.vehicle_type if vehicle else 'Unknown',
                    'color': vehicle.color if vehicle else 'Unknown'
                },
                'parking_session': {
                    'entry_id': entry.id,
                    'entry_time': entry.entry_time.isoformat(),
                    'exit_time': entry.exit_time.isoformat() if entry.exit_time else None,
                    'spot_number': entry.parking_spot,
                    'camera_id': entry.camera_id
                },
                'payment': {
                    'payment_id': payment.id,
                    'amount': payment.amount,
                    'currency': payment.currency,
                    'method': payment.payment_method,
                    'status': payment.status.value,
                    'paid_at': payment.paid_at.isoformat() if payment.paid_at else None
                }
            }
            
            if include_qr_code:
                # Generate QR code data (actual QR generation would happen client-side)
                invoice['qr_data'] = {
                    'payment_id': payment.id,
                    'amount': payment.amount,
                    'currency': payment.currency
                }
            
            return invoice
            
        except Exception as e:
            logger.error(f"Error generating invoice: {e}")
            return {'error': str(e)}
        finally:
            self.db_manager.close_session(session)
    
    def integrate_payment_gateway(
        self,
        payment_id: int,
        gateway: str = 'stripe',
        **gateway_kwargs
    ) -> Dict[str, Any]:
        """
        Integrate with external payment gateway.
        This is a template - implement actual gateway integration as needed.
        
        Args:
            payment_id: Payment ID
            gateway: Payment gateway name (stripe, paypal, etc.)
            **gateway_kwargs: Gateway-specific parameters
            
        Returns:
            Dictionary with gateway response
        """
        session = self.db_manager.get_session()
        try:
            payment = session.query(Payment).get(payment_id)
            
            if not payment:
                return {'success': False, 'error': 'Payment not found'}
            
            # Template for gateway integration
            # In production, implement actual API calls to payment providers
            
            if gateway.lower() == 'stripe':
                # Example Stripe integration (pseudo-code)
                # import stripe
                # stripe.api_key = STRIPE_SECRET_KEY
                # intent = stripe.PaymentIntent.create(
                #     amount=int(payment.amount * 100),  # Convert to cents
                #     currency=payment.currency.lower(),
                #     payment_method_types=['card'],
                # )
                
                gateway_response = {
                    'gateway': 'stripe',
                    'status': 'pending',
                    'message': 'Stripe integration template - implement actual API call'
                }
                
            elif gateway.lower() == 'paypal':
                # Example PayPal integration (pseudo-code)
                gateway_response = {
                    'gateway': 'paypal',
                    'status': 'pending',
                    'message': 'PayPal integration template - implement actual API call'
                }
            else:
                gateway_response = {
                    'gateway': gateway,
                    'status': 'error',
                    'message': f'Unsupported gateway: {gateway}'
                }
            
            return {
                'success': True,
                'payment_id': payment_id,
                'amount': payment.amount,
                'gateway_response': gateway_response
            }
            
        except Exception as e:
            logger.error(f"Gateway integration error: {e}")
            return {'success': False, 'error': str(e)}
        finally:
            self.db_manager.close_session(session)


# Global payment instance
_payment_instance: Optional[PaymentModule] = None


def get_payment_module(db_manager: DatabaseManager = None) -> PaymentModule:
    """Get or create the global payment module instance."""
    global _payment_instance
    if _payment_instance is None:
        _payment_instance = PaymentModule(db_manager)
    return _payment_instance
