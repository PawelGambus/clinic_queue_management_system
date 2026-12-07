"""MOCK of the existing Clinic System. All function names here are invented."""


class ClinicSystem:
    def __init__(self, collector):
        self.collector = collector
        self.sent = []  # (patient_id, qr_url) "sent" with booking confirmations

    def bookAppointment(self, patient_id, doctor_id, visit_type, slot):
        url = self.collector.onAppointmentBooked(patient_id, doctor_id, visit_type, slot)
        if url:
            self.sendBookingConfirmation(patient_id, url)
        return url

    def sendBookingConfirmation(self, patient_id, qr_url):
        self.sent.append((patient_id, qr_url))

    def checkInPatient(self, patient_id):
        self.collector.onPatientCheckedIn(patient_id)

    def openCard(self, patient_id, doctor_id):
        self.collector.onCardOpened(patient_id, doctor_id)

    def closeCard(self, patient_id, doctor_id):
        self.collector.onCardClosed(patient_id, doctor_id)
