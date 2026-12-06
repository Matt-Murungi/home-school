import 'models.dart';

/// Everything the parent and teacher apps need from the local demo core. The concrete adapter is
/// [DemoApi]; widget tests use a fake implementing the same interface.
abstract interface class DemoGateway {
  Future<DemoCatalogue> catalogue();
  Future<List<ParentChild>> parentHome();
  Future<ParentChild> addChild(AddChildRequest request);
  Future<List<DemoSession>> sessions();
  Future<DemoSession> session(String id);
  Future<DemoSession> confirm(String id);
  Future<DemoSession> checkIn(
    String id, {
    required double lat,
    required double lng,
  });
  Future<DemoSession> adultPresent(String id, bool present);
  Future<DemoSession> checkOut(String id);
  Future<DemoSessionLog> submitLog(String id, SubmitLogRequest request);
  Future<DemoProgress> progress(String childId);
  Future<DemoHandover> handover(String sessionId);
  Future<void> markHandoverRead(String handoverId);
}
