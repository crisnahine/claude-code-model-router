# Messages

One line for each message, as the dish writes it:

    KB4 311 wave=2.4 gust=17.9 pressure=1009.2
    KB4 314 wave=2.6 gust=19.0 pressure=1008.8 lost=312-313

The buoy, the number of the message, and what it measured. The numbers of a buoy go up by one from message to message. `lost`
says which ones the buoy could not send. The station asks for them with a request:

    {"buoy": "KB4", "again": [312, 313]}

The weather service wants the messages of a buoy in the order in which the buoy sent them. A request may come at any time
after the message that made us ask.
