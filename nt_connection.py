import ntcore


class NTConnection:
    def __init__(self):
        self._inst = ntcore.NetworkTableInstance.getDefault()
        self._connected = False
        self._publishers: dict[str, ntcore.DoublePublisher] = {}
        self._subscribers: dict[str, ntcore.DoubleSubscriber] = {}
        self._status_callback = None

    @property
    def connected(self) -> bool:
        return self._connected

    def set_status_callback(self, callback):
        self._status_callback = callback

    def connect(self, team_number: int = 0, ip: str = ""):
        if self._connected:
            self.disconnect()

        self._inst.startClient4("PIDTuner")

        if ip:
            self._inst.setServer(ip, ntcore.NetworkTableInstance.kDefaultPort4)
        elif team_number > 0:
            self._inst.setServerTeam(team_number)
        else:
            return

        self._connected = True
        if self._status_callback:
            self._status_callback(True)

    def disconnect(self):
        for pub in self._publishers.values():
            pub.close()
        self._publishers.clear()

        for sub in self._subscribers.values():
            sub.close()
        self._subscribers.clear()

        self._inst.stopClient()
        self._connected = False
        if self._status_callback:
            self._status_callback(False)

    def is_robot_connected(self) -> bool:
        return self._inst.isConnected()

    def publish_gain(self, key: str, value: float):
        if key not in self._publishers:
            topic = self._inst.getDoubleTopic(key)
            self._publishers[key] = topic.publish()
        self._publishers[key].set(value)

    def subscribe_value(self, key: str) -> None:
        if key not in self._subscribers:
            topic = self._inst.getDoubleTopic(key)
            self._subscribers[key] = topic.subscribe(0.0)

    def get_value(self, key: str) -> float:
        if key in self._subscribers:
            return self._subscribers[key].get()
        return 0.0

    def clear_subscriptions(self):
        for sub in self._subscribers.values():
            sub.close()
        self._subscribers.clear()

    def get_topic_names(self) -> list[str]:
        """Return all NT topic names (doubles only)."""
        names = []
        for topic in self._inst.getTopics():
            if topic.getTypeString() == "double":
                names.append(topic.getName())
        names.sort()
        return names

    def clear_publishers(self):
        for pub in self._publishers.values():
            pub.close()
        self._publishers.clear()
