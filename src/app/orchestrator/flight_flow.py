from datetime import datetime
from typing import Dict, Any, List

def get_next_flight_step(flight_params: Dict[str, Any], invalid_date: bool = False, invalid_return_date: bool = False) -> str:
    if not flight_params.get("origin") or not flight_params.get("destination"):
        return "awaiting_origin_dest"
    elif invalid_date:
        return "invalid_departure_date"
    elif not flight_params.get("departure_date"):
        return "awaiting_departure_date"
    elif not flight_params.get("journey_type"):
        return "awaiting_journey_type"
    elif flight_params.get("journey_type") == "Round Trip":
        if invalid_return_date:
            return "invalid_return_date"
        elif not flight_params.get("return_date"):
            return "awaiting_return_date"
        else:
            return "ready_to_search"
    else:
        return "ready_to_search"

def get_flight_contextual_reminder(step: str, state: Dict[str, Any]) -> str | None:
    flight_params = state.get("flight_params") or {}
    selected_flight = state.get("selected_flight") or {}
    passenger_count = state.get("passenger_count") or {}
    passengers_details = state.get("passengers_details") or []
    current_passenger_index = state.get("current_passenger_index") or 0

    if step == "awaiting_origin_dest":
        if flight_params.get("origin"):
            return f"You're leaving from {flight_params['origin']}. Which city are you flying to?"
        if flight_params.get("destination"):
            return f"You're flying to {flight_params['destination']}. Which city are you leaving from?"
        return "Where are you flying from? You can also send both cities together, like Mangalore to Bangalore (IXE to BLR)."
    elif step == "awaiting_departure_date":
        return "Could you please provide your departure date (e.g. 'tomorrow' or 'next Monday')?"
    elif step == "invalid_departure_date":
        return "Please enter a valid present or future date to proceed with your booking."
    elif step == "awaiting_journey_type":
        return "To proceed, are you planning a one-way or round trip journey?"
    elif step == "awaiting_return_date":
        return "Could you please provide your return date (e.g. 'next Sunday' or 'in 5 days') for the round trip?"
    elif step == "invalid_return_date":
        return "Please enter a valid return date that is on or after your departure date."
    elif step == "flight_selecting":
        return "Please select one of the suggested flight options above to proceed, or let me know if you would like to see more options."
    elif step == "awaiting_passenger_count":
        return "To continue, could you please specify how many passengers will be traveling?"
    elif step == "verify_passenger_count":
        return "Please verify the passenger count details above. If correct, click 'Yes' or reply 'Yes' to proceed."
    elif step == "awaiting_passenger_details":
        total_pax = passenger_count.get("total") if isinstance(passenger_count, dict) else (int(passenger_count) if passenger_count else 1)
        pax_num = current_passenger_index + 1
        pax = passengers_details[current_passenger_index] if current_passenger_index < len(passengers_details) else {}
        if not pax.get("name"):
            return f"Please provide the Full Name for Passenger {pax_num} of {total_pax} (as per passport) to proceed."
        elif not pax.get("email"):
            return f"Please provide the Email Address for {pax.get('name')} to proceed."
        elif not pax.get("contact"):
            return f"Please provide the Contact Number for {pax.get('name')} to proceed."
        elif not pax.get("passport"):
            return f"Please provide the Passport Number for {pax.get('name')} to proceed."
        return f"Please provide the passenger details for Passenger {pax_num} of {total_pax} to proceed."
    elif step in ["awaiting_payment", "flight_summary", "flight_awaiting_payment"]:
        airline = selected_flight.get("airline_name") or selected_flight.get("airline") or "your flight"
        return f"Please click the 'Proceed With Booking' button above to complete booking {airline}."
    return None

def handle_flight_clarification(step: str, state: Dict[str, Any]) -> Dict[str, Any]:
    msg = ""
    replies = []
    options = []
    ticket = None
    
    flight_params = state.get("flight_params") or {}
    selected_flight = state.get("selected_flight") or {}
    passenger_count = state.get("passenger_count") or {}
    passengers_details = state.get("passengers_details") or []
    current_passenger_index = state.get("current_passenger_index") or 0

    if step == "awaiting_origin_dest":
        prompt = get_flight_contextual_reminder(step, state)
        msg = " ".join(filter(None, [state.get("pending_clarification"), prompt]))
    elif step == "invalid_departure_date":
        msg = "Oops! It looks like the date you entered is in the past. Could you please provide a valid departure date? For example, you could say \"tomorrow\", \"next Monday\", or any upcoming date."
        replies = ["Today", "Tomorrow"]
    elif step == "awaiting_departure_date":
        msg = f"When are you departing from {flight_params['origin']} to {flight_params['destination']}? You can say tomorrow or enter a date."
        replies = ["Today", "Tomorrow"]
    elif step == "awaiting_journey_type":
        msg = "Are you planning a one-way or return journey?"
        replies = ["One Way", "Round Trip"]
    elif step == "awaiting_return_date":
        msg = "When are you returning? You can say \"in 3 days,\" \"next Sunday,\" or enter any specific return date."
        replies = ["In 3 days", "In 5 days", "In 1 week"]
    elif step == "invalid_return_date":
        msg = "Oops! Your return date cannot be before your departure date. When would you like to return?"
        replies = ["In 3 days", "In 5 days", "In 1 week"]
    elif step == "flight_selecting":
        options_to_show = state.get("options_to_show") or []
        if len(options_to_show) == 1:
            msg = "Here's the flight I found for you based on your request. Would you like to proceed with this one, or see all available options?"
            replies = ["Proceed with this option", "See all options"]
        else:
            msg = "Here are the flight options. Click to choose your preferred one."
    elif step == "awaiting_passenger_count":
        msg = "How many adults, children, and infants will be traveling? For instance, you could say '2 adults, 2 children, 1 infant'."
        replies = ["1 adult", "2 adults", "2 adults, 1 child"]
    elif step == "verify_passenger_count":
        count = state.get("passenger_count", {})
        if isinstance(count, dict):
            adults = count.get('adults', 1)
            children = count.get('children', 0)
            infants = count.get('infants', 0)
        else:
            adults = int(count) if count else 1
            children = 0
            infants = 0
        msg = f"Wonderful! Please verify the number of passengers.\n- Adults: {adults}\n- Children: {children}\n- Infants: {infants}"
        replies = ["Yes", "No"]
    elif step == "awaiting_passenger_details":
        pax_idx = state.get("current_passenger_index") or 0
        pax_list = state.get("passengers_details") or []
        pax = {}
        if pax_idx < len(pax_list):
            pax = pax_list[pax_idx]
            
        missing = []
        if not pax.get("name"): missing.append("Name")
        if not pax.get("email"): missing.append("Email")
        if not pax.get("contact"): missing.append("Contact No")
        if not pax.get("passport"): missing.append("Passport No")
        
        cnt = state.get("passenger_count")
        if isinstance(cnt, dict):
            total_pax = cnt.get("total") or cnt.get("adults", 1) or 1
        elif isinstance(cnt, int):
            total_pax = cnt
        elif pax_list:
            total_pax = len(pax_list)
        else:
            total_pax = 1
        pax_label = f"Passenger {pax_idx + 1} of {total_pax}"
        
        clarification = state.get("pending_clarification")
        prefix = f"{clarification}\n\n" if clarification else ""
        
        if len(missing) == 4:
            msg = f"{prefix}Please provide the Name, Email, Contact No, Passport No for {pax_label} to proceed."
        elif not pax.get("name"):
            msg = f"{prefix}Please enter the Full Name for {pax_label} (as per government ID/passport):"
        elif not pax.get("email"):
            msg = f"{prefix}Please enter the Email Address for {pax.get('name')}:"
        elif not pax.get("contact"):
            msg = f"{prefix}Please enter the Contact Number for {pax.get('name')} (with country code, e.g. +919876543210):"
        elif not pax.get("passport"):
            msg = f"{prefix}Please enter the Passport Number for {pax.get('name')}:"
        else:
            msg = f"{prefix}Please provide the {', '.join(missing)} for {pax_label} to proceed."
            
    elif step in ["awaiting_payment", "flight_summary", "flight_awaiting_payment"]:
        origin = state.get("flight_params", {}).get("origin", "Origin")
        destination = state.get("flight_params", {}).get("destination", "Destination")
        
        base_link = selected_flight.get("booking_link") or "https://flights.google.com"
        if "?" in base_link:
            link = f"{base_link}&origin={origin}&destination={destination}"
        else:
            link = f"{base_link}?origin={origin}&destination={destination}"
            
        airline = selected_flight.get("airline_name") or selected_flight.get("airline") or "Airline"
        flight_no = selected_flight.get("flight_numbers") or ""
        flight_class = selected_flight.get("class") or selected_flight.get("flight_class") or "Economy"
        today_date = datetime.now().strftime("%Y-%m-%d")
        dep_date = flight_params.get("departure_date", today_date)
        return_date = flight_params.get("return_date")
        journey_type = flight_params.get("journey_type", "One Way")
        dep_time = selected_flight.get("departure_time") or "00:00"
        arr_time = selected_flight.get("arrival_time") or "00:00"
        
        raw_price = selected_flight.get('price', 'N/A')
        flight_nums = selected_flight.get('flight_numbers', '')
        if raw_price == flight_nums or raw_price == 'N/A':
            pricing_list = selected_flight.get('pricing', [])
            raw_price = pricing_list[0].get('price', 'N/A') if pricing_list else 'N/A'
            
        cnt = state.get("passenger_count")
        if isinstance(cnt, dict):
            total_pax = cnt.get("total") or cnt.get("adults", 1) or len(passengers_details) or 1
        elif isinstance(cnt, int):
            total_pax = cnt
        elif passengers_details:
            total_pax = len(passengers_details)
        else:
            total_pax = 1
        try:
            price_digits = int("".join(filter(str.isdigit, raw_price.split(".")[0])))
            total_calc = price_digits * total_pax
            total_price_str = f"₹{total_calc:,}.00"
        except:
            total_price_str = raw_price
            
        pax_names = [p.get("name", f"Passenger {i+1}") for i, p in enumerate(passengers_details)] if passengers_details else [state.get("passenger_details", {}).get("name", "Passenger 1")]
        pax_str = ", ".join(pax_names)
        
        trip_label = "Round Trip 🔁" if journey_type == "Round Trip" else "One Way ➡️"
        date_line = f"📅 Outbound Date: {dep_date}\n🔄 Return Date: {return_date}" if journey_type == "Round Trip" and return_date else f"📅 Departure Date: {dep_date}"
        
        msg = f"Perfect! Let's proceed with your booking.\n\n📋 Booking Summary ({trip_label})\n\n✈️ Flight: {airline} ({flight_no})\n🛫 Route: {origin.upper()} ➔ {destination.upper()}\n{date_line}\n⏰ Outbound Time: {dep_time} - {arr_time}\n💺 Class: {flight_class}\n👥 Passengers ({total_pax}): {pax_str}\n💰 Total Price: {total_price_str}"
        replies = []
        options = [{"type": "action_button", "label": "Proceed With Booking", "url": link}]
        
    elif step == "booking_confirmed":
        ticket = state.get("ticket")
        msg = state.get("final_response") or "You can view the existing booking details."

    return {"final_response": msg, "quick_replies": replies, "options_to_show": options, "ticket": ticket}
